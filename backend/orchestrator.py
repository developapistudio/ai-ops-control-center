"""Two-subagent orchestrator: QualifierAgent -> SecurityAuditor + MCP tool calls & tracing."""

from __future__ import annotations

import time
import uuid
from typing import Any, Optional

from backend.guardrails import run_security_audit
from backend.llm_client import UnifiedLLMClient
from backend.schemas import (
    AgentTraceRecord,
    IntakeRequest,
    IntakeResponse,
    TraceStep,
)
from mcp_server.server import log_audit_event, search_leads, upsert_lead


class AgentOrchestrator:
    """Executes QualifierAgent, SecurityAuditor, and MCP actions with full trace persistence."""

    def __init__(self, llm_client: Optional[UnifiedLLMClient] = None) -> None:
        self.llm = llm_client or UnifiedLLMClient()

    def process_intake(
        self,
        request: IntakeRequest,
        *,
        persist: bool = True,
    ) -> IntakeResponse:
        trace_id = f"tr-{uuid.uuid4().hex[:12]}"
        started_total = time.perf_counter()
        steps: list[TraceStep] = []

        def add_step(
            *,
            name: str,
            kind: str,
            status: str,
            duration_ms: int,
            inp: dict[str, Any],
            out: dict[str, Any],
        ) -> None:
            steps.append(
                TraceStep(
                    step_index=len(steps),
                    name=name,
                    kind=kind,  # type: ignore[arg-type]
                    status=status,  # type: ignore[arg-type]
                    duration_ms=max(0, int(duration_ms)),
                    input=inp,
                    output=out,
                )
            )

        # ------------------------------------------------------------------
        # Sub-Agent 1 (Step 0): mcp::search_leads — check existing card
        # ------------------------------------------------------------------
        existing_lead: Optional[dict[str, Any]] = None
        if persist:
            t0 = time.perf_counter()
            matches = search_leads(query=request.chat_id, limit=5)
            existing_lead = next(
                (m for m in matches if m.get("external_chat_id") == request.chat_id),
                None,
            )
            add_step(
                name="mcp::search_leads",
                kind="mcp_tool",
                status="ok",
                duration_ms=int(round((time.perf_counter() - t0) * 1000.0)),
                inp={"query": request.chat_id, "limit": 5},
                out={
                    "found": existing_lead is not None,
                    "existing_grade": (existing_lead or {}).get("lead_grade"),
                    "update_count": (existing_lead or {}).get("update_count"),
                },
            )

        # ------------------------------------------------------------------
        # Sub-Agent 1 (Step 1): QualifierAgent -> LeadQualificationResult JSON
        # ------------------------------------------------------------------
        llm_res = self.llm.qualify(
            messages=request.messages,
            existing_lead=existing_lead,
            provider_override=request.provider_override,
            model_override=request.model_override,
        )
        add_step(
            name="QualifierAgent",
            kind="subagent",
            status="warn" if llm_res.used_fallback else "ok",
            duration_ms=llm_res.latency_ms,
            inp={
                "chat_id": request.chat_id,
                "channel": request.channel,
                "messages_count": len(request.messages),
                "has_existing_lead": existing_lead is not None,
                "provider": llm_res.provider,
                "model": llm_res.model,
            },
            out={
                "lead_grade": llm_res.qualification.lead_grade,
                "confidence": llm_res.qualification.confidence,
                "extracted": llm_res.qualification.extracted.model_dump(),
                "used_fallback": llm_res.used_fallback,
                "repair_attempted": llm_res.repair_attempted,
            },
        )

        # ------------------------------------------------------------------
        # Sub-Agent 2 (Step 2): SecurityAuditor -> deterministic guardrails
        # ------------------------------------------------------------------
        t2 = time.perf_counter()
        audit_outcome = run_security_audit(request.messages, llm_res.qualification)
        final_result = audit_outcome.result
        add_step(
            name="SecurityAuditor",
            kind="subagent",
            status=(
                "blocked"
                if final_result.detected_prompt_injection
                else ("warn" if audit_outcome.guardrail_triggered else "ok")
            ),
            duration_ms=int(round((time.perf_counter() - t2) * 1000.0)),
            inp={
                "draft_grade": llm_res.qualification.lead_grade,
                "draft_phone": llm_res.qualification.extracted.phone,
            },
            out={
                "final_grade": final_result.lead_grade,
                "guardrail_triggered": audit_outcome.guardrail_triggered,
                "detected_prompt_injection": final_result.detected_prompt_injection,
                "needs_human": final_result.needs_human,
                "reasons": audit_outcome.reasons,
            },
        )

        # ------------------------------------------------------------------
        # Action Layer (MCP): SPAM -> log_audit_event; else -> upsert_lead
        # ------------------------------------------------------------------
        lead_id: Optional[int] = None
        crm_action: str = "created"

        if persist:
            if final_result.lead_grade == "SPAM":
                t3 = time.perf_counter()
                audit_res = log_audit_event(
                    chat_id=request.chat_id,
                    event_type="spam_blocked",
                    payload={
                        "trace_id": trace_id,
                        "channel": request.channel,
                        "summary": final_result.crm_summary,
                        "sample": request.messages[0][:240],
                    },
                )
                crm_action = "logged_spam"
                add_step(
                    name="mcp::log_audit_event",
                    kind="mcp_tool",
                    status="warn",
                    duration_ms=int(round((time.perf_counter() - t3) * 1000.0)),
                    inp={"chat_id": request.chat_id, "event_type": "spam_blocked"},
                    out=audit_res,
                )
            else:
                lead_payload: dict[str, Any] = {
                    "lead_grade": final_result.lead_grade,
                    "service_category": final_result.extracted.service_category,
                    "area_sqm": final_result.extracted.area_sqm,
                    "budget_rub": final_result.extracted.budget_rub,
                    "deadline_days": final_result.extracted.deadline_days,
                    "phone": final_result.extracted.phone,
                    "contact_name": final_result.extracted.contact_name,
                    "preferred_contact_time": final_result.extracted.preferred_contact_time,
                    "needs_human": final_result.needs_human,
                    "detected_prompt_injection": final_result.detected_prompt_injection,
                    "confidence": final_result.confidence,
                    "crm_summary": final_result.crm_summary,
                    "missing_critical_fields": final_result.missing_critical_fields,
                    "evidence_quotes": final_result.evidence_quotes,
                }
                t3 = time.perf_counter()
                upsert_res = upsert_lead(
                    external_chat_id=request.chat_id,
                    lead_data=lead_payload,
                )
                lead_id = int(upsert_res["lead_id"])
                is_update = bool(upsert_res["is_update"])
                if final_result.lead_grade == "ESCALATE":
                    crm_action = "escalated_updated" if is_update else "escalated_created"
                else:
                    crm_action = "updated" if is_update else "created"

                add_step(
                    name="mcp::upsert_lead",
                    kind="mcp_tool",
                    status="ok",
                    duration_ms=int(round((time.perf_counter() - t3) * 1000.0)),
                    inp={"external_chat_id": request.chat_id, "lead_grade": final_result.lead_grade},
                    out={
                        "lead_id": lead_id,
                        "is_update": is_update,
                        "update_count": upsert_res["update_count"],
                    },
                )

                if final_result.detected_prompt_injection or final_result.lead_grade == "ESCALATE":
                    t4 = time.perf_counter()
                    event_type = (
                        "prompt_injection_blocked"
                        if final_result.detected_prompt_injection
                        else "human_escalation"
                    )
                    esc_res = log_audit_event(
                        chat_id=request.chat_id,
                        event_type=event_type,
                        payload={
                            "trace_id": trace_id,
                            "reasons": audit_outcome.reasons,
                            "summary": final_result.crm_summary,
                        },
                    )
                    add_step(
                        name="mcp::log_audit_event",
                        kind="mcp_tool",
                        status="blocked" if final_result.detected_prompt_injection else "warn",
                        duration_ms=int(round((time.perf_counter() - t4) * 1000.0)),
                        inp={"chat_id": request.chat_id, "event_type": event_type},
                        out=esc_res,
                    )

        elapsed_ms = int(round((time.perf_counter() - started_total) * 1000.0))
        total_latency_ms = max(elapsed_ms, llm_res.latency_ms)

        trace_record = AgentTraceRecord(
            trace_id=trace_id,
            chat_id=request.chat_id,
            provider=llm_res.provider,
            model=llm_res.model,
            lead_grade=final_result.lead_grade,
            steps_json=steps,
            prompt_tokens=llm_res.prompt_tokens,
            completion_tokens=llm_res.completion_tokens,
            cost_usd=llm_res.cost_usd,
            latency_ms=total_latency_ms,
            guardrail_triggered=audit_outcome.guardrail_triggered,
            used_fallback=llm_res.used_fallback,
        )

        if persist:
            from backend.database import get_session_factory, repo_save_trace

            with get_session_factory()() as session:
                saved = repo_save_trace(session, trace_record.model_dump())
                trace_record.id = saved.id
                trace_record.created_at = saved.created_at.isoformat() if saved.created_at else None

        return IntakeResponse(
            trace_id=trace_id,
            result=final_result,
            crm_action=crm_action,  # type: ignore[arg-type]
            lead_id=lead_id,
            trace=trace_record,
        )
