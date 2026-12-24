"""FastAPI application for AI Ops Control Center."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.database import (
    configure_database,
    get_db,
    get_engine,
    lead_orm_to_dict,
    repo_clear_leads,
    repo_delete_lead,
    repo_get_lead,
    repo_get_stats_summary,
    repo_get_traces,
    repo_search_leads,
    trace_orm_to_dict,
)
from backend.orchestrator import AgentOrchestrator
from backend.schemas import EvalSummary, IntakeRequest, IntakeResponse
from mcp_server.server import build_mcp_server

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve_reports_dir() -> Path:
    configured = os.getenv("EVAL_REPORTS_DIR", "eval/reports").strip() or "eval/reports"
    p = Path(configured)
    return p if p.is_absolute() else (REPO_ROOT / p)


def _should_mount_mcp() -> bool:
    return os.getenv("MCP_ENABLE_HTTP_MOUNT", "true").strip().lower() in {"1", "true", "yes"}


mcp_mounted = build_mcp_server(streamable_http_path="/", stateless_http=True)
mcp_http_app = mcp_mounted.streamable_http_app() if _should_mount_mcp() else None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_database()
    if mcp_http_app is not None and mcp_mounted.session_manager is not None:
        async with mcp_mounted.session_manager.run():
            yield
    else:
        yield


app = FastAPI(
    title="AI Ops Control Center API",
    version="1.0.0",
    description=(
        "Панель управления AI-агентами квалификации и маршрутизации обращений: "
        "FastAPI + 2 суб-агента (QualifierAgent -> SecurityAuditor) + FastMCP (ai-ops-crm-mcp)."
    ),
    lifespan=lifespan,
)

cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
cors_origins = [origin.strip() for origin in cors_raw.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if mcp_http_app is not None:
    app.mount("/mcp", mcp_http_app)


def get_orchestrator() -> AgentOrchestrator:
    return AgentOrchestrator()


@app.get("/health")
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "ai-ops-control-center",
        "db_dialect": get_engine().dialect.name,
        "llm_provider": os.getenv("LLM_PROVIDER", "mock"),
        "mcp_server": mcp_mounted.name,
        "mcp_http_mounted": mcp_http_app is not None,
    }


@app.post("/api/intake", response_model=IntakeResponse)
def intake_dialog(
    request: IntakeRequest,
    orchestrator: AgentOrchestrator = Depends(get_orchestrator),
) -> IntakeResponse:
    """Process incoming client messages via QualifierAgent -> SecurityAuditor -> MCP."""
    return orchestrator.process_intake(request, persist=True)


@app.get("/api/leads")
def list_leads(
    query: str = Query(default=""),
    grade: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = repo_search_leads(db, query=query, grade=grade, limit=limit)
    items = [lead_orm_to_dict(r) for r in rows]
    by_grade = {"A": 0, "B": 0, "C": 0, "ESCALATE": 0}
    for item in items:
        g = item["lead_grade"]
        if g in by_grade:
            by_grade[g] += 1
    return {"items": items, "total": len(items), "by_grade": by_grade}


@app.get("/api/leads/{chat_id}")
def get_lead_detail(chat_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    row = repo_get_lead(db, chat_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Lead not found: {chat_id}")
    traces = [trace_orm_to_dict(t) for t in repo_get_traces(db, chat_id=chat_id, limit=20)]
    return {"lead": lead_orm_to_dict(row), "traces": traces}


@app.delete("/api/leads/{chat_id}")
def delete_lead(chat_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    deleted = repo_delete_lead(db, chat_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Lead not found: {chat_id}")
    return {"deleted": True, "external_chat_id": chat_id}


@app.delete("/api/leads")
def clear_leads(
    x_eval_cleanup: Optional[str] = Header(default=None, alias="X-Eval-Cleanup"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if (x_eval_cleanup or "").strip().lower() != "true":
        raise HTTPException(
            status_code=403,
            detail="Missing required header: X-Eval-Cleanup: true",
        )
    deleted_count = repo_clear_leads(db)
    return {"cleared": True, "deleted_count": deleted_count}


@app.get("/api/traces")
def list_traces(
    chat_id: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = repo_get_traces(db, chat_id=chat_id, limit=limit)
    items = [trace_orm_to_dict(r) for r in rows]
    return {"items": items, "total": len(items)}


@app.get("/api/stats")
def get_stats(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Same aggregated KPI summary exposed by MCP resource crm://stats/summary."""
    return repo_get_stats_summary(db)


@app.get("/api/eval-report", response_model=EvalSummary)
def get_eval_report() -> EvalSummary:
    report_path = _resolve_reports_dir() / "eval_report.json"
    if not report_path.exists():
        return EvalSummary(
            status="empty",
            dataset_path="eval/golden_dialogs.jsonl",
            usd_to_rub=float(os.getenv("EVAL_USD_TO_RUB", "92.5")),
            notes=[
                "Отчёт ещё не сгенерирован. Запустите: python eval/run_eval.py --mode direct --dry-run-mock"
            ],
        )
    with report_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return EvalSummary(**data)


@app.get("/api/mcp/info")
def get_mcp_info() -> dict[str, Any]:
    return {
        "server_name": mcp_mounted.name,
        "http_mounted": mcp_http_app is not None,
        "http_path": "/mcp" if mcp_http_app is not None else None,
        "tools": ["search_leads", "upsert_lead", "get_agent_traces", "log_audit_event"],
        "resources": ["crm://stats/summary"],
    }
