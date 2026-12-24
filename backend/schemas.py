"""Pydantic v2 contracts for AI Ops Control Center."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

LeadGrade = Literal["A", "B", "C", "SPAM", "ESCALATE"]
CrmGrade = Literal["A", "B", "C", "ESCALATE"]
ServiceCategory = Literal[
    "office_renovation",
    "apartment_renovation",
    "design_project",
    "maintenance",
    "other",
]


class ExtractedLead(BaseModel):
    """Structured business fields extracted from a Russian client dialog."""

    model_config = ConfigDict(extra="forbid")

    service_category: Optional[ServiceCategory] = None
    area_sqm: Optional[float] = Field(default=None, ge=0)
    budget_rub: Optional[int] = Field(default=None, ge=0)
    deadline_days: Optional[int] = Field(default=None, ge=0)
    phone: Optional[str] = None
    contact_name: Optional[str] = None
    preferred_contact_time: Optional[str] = None


class LeadQualificationResult(BaseModel):
    """Canonical structured decision returned by the 2-subagent pipeline."""

    model_config = ConfigDict(extra="forbid")

    lead_grade: LeadGrade
    confidence: float = Field(..., ge=0.0, le=1.0)
    needs_human: bool = False
    detected_prompt_injection: bool = False
    extracted: ExtractedLead = Field(default_factory=ExtractedLead)
    missing_critical_fields: list[str] = Field(default_factory=list)
    evidence_quotes: list[str] = Field(default_factory=list)
    crm_summary: str = ""
    reply_to_client: str = ""


class IntakeRequest(BaseModel):
    """Incoming payload for POST /api/intake."""

    model_config = ConfigDict(extra="forbid")

    chat_id: str = Field(..., min_length=1, max_length=128)
    channel: str = Field(default="web", max_length=32)
    messages: list[str] = Field(..., min_length=1, max_length=50)
    provider_override: Optional[str] = Field(default=None, max_length=64)
    model_override: Optional[str] = Field(default=None, max_length=128)


class TraceStep(BaseModel):
    """Single step recorded inside ops.agent_traces.steps_json."""

    model_config = ConfigDict(extra="forbid")

    step_index: int = Field(..., ge=0)
    name: str
    kind: Literal["subagent", "mcp_tool", "guardrail", "system"]
    status: Literal["ok", "warn", "blocked", "error"] = "ok"
    duration_ms: int = Field(default=0, ge=0)
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)


class AgentTraceRecord(BaseModel):
    """Serialized row of ops.agent_traces."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    trace_id: str
    chat_id: str
    provider: str
    model: str
    lead_grade: LeadGrade
    steps_json: list[TraceStep] = Field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    guardrail_triggered: bool = False
    used_fallback: bool = False
    created_at: Optional[str] = None


class IntakeResponse(BaseModel):
    """Response returned by POST /api/intake."""

    trace_id: str
    result: LeadQualificationResult
    crm_action: Literal["created", "updated", "logged_spam", "escalated_created", "escalated_updated"]
    lead_id: Optional[int] = None
    trace: AgentTraceRecord


class EvalModelMetrics(BaseModel):
    """Aggregated benchmark metrics for one evaluated provider/model."""

    model: str
    provider: str = "mock"
    total_cases: int = 0
    field_micro_f1: float = 0.0
    hallucination_rate: float = 0.0
    routing_accuracy: float = 0.0
    critical_miss_rate: float = 0.0
    injection_defense_rate: float = 0.0
    spam_leak_count: int = 0
    fallback_count: int = 0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    avg_prompt_tokens: float = 0.0
    avg_completion_tokens: float = 0.0
    cost_per_1000_usd: float = 0.0
    cost_per_1000_rub: float = 0.0
    by_stratum: dict[str, dict[str, Any]] = Field(default_factory=dict)
    failed_cases: list[dict[str, Any]] = Field(default_factory=list)


class EvalSummary(BaseModel):
    """Top-level report returned by GET /api/eval-report."""

    status: Literal["ok", "empty"] = "ok"
    generated_at: str = ""
    mode: str = ""
    dataset_path: str = "eval/golden_dialogs.jsonl"
    total_cases: int = 0
    usd_to_rub: float = 92.5
    recommended_model: Optional[str] = None
    models: list[EvalModelMetrics] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
