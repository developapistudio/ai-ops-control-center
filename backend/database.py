"""Database layer: PostgreSQL (ops schema) with SQLite in-memory fallback for pytest."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Generator, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    Integer,
    JSON,
    Text,
    create_engine,
    delete,
    func,
    or_,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""


class LeadORM(Base):
    """ORM model aligned with db/init.sql ops.leads."""

    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint("lead_grade IN ('A', 'B', 'C', 'ESCALATE')", name="ck_leads_grade"),
        {"schema": "ops"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_chat_id: Mapped[str] = mapped_column(Text, unique=True, nullable=False, index=True)
    lead_grade: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    service_category: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    area_sqm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    budget_rub: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    deadline_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(Text, nullable=True, index=True)
    contact_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    preferred_contact_time: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    needs_human: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    detected_prompt_injection: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    crm_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    missing_critical_fields: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    evidence_quotes: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    update_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class AgentTraceORM(Base):
    """ORM model aligned with db/init.sql ops.agent_traces."""

    __tablename__ = "agent_traces"
    __table_args__ = {"schema": "ops"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trace_id: Mapped[str] = mapped_column(Text, unique=True, nullable=False, index=True)
    chat_id: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    provider: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    model: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lead_grade: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    guardrail_triggered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    used_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class AuditLogORM(Base):
    """ORM model aligned with db/init.sql ops.audit_logs."""

    __tablename__ = "audit_logs"
    __table_args__ = {"schema": "ops"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True, index=True)
    event_type: Mapped[Optional[str]] = mapped_column(Text, nullable=True, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker[Session]] = None
_current_url: Optional[str] = None


def _build_engine(database_url: str) -> Engine:
    if database_url.startswith("sqlite"):
        kwargs: dict[str, Any] = {
            "connect_args": {"check_same_thread": False},
            "future": True,
        }
        if ":memory:" in database_url:
            kwargs["poolclass"] = StaticPool
        engine = create_engine(database_url, **kwargs)
        return engine.execution_options(schema_translate_map={"ops": None})
    return create_engine(database_url, pool_pre_ping=True, future=True)


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///:memory:").strip() or "sqlite:///:memory:"


def configure_database(database_url: Optional[str] = None) -> Engine:
    global _engine, _session_factory, _current_url
    url = database_url or get_database_url()
    if _engine is not None:
        _engine.dispose()
    _engine = _build_engine(url)
    _current_url = url
    _session_factory = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    init_db(_engine)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        return configure_database()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _session_factory is None:
        configure_database()
    assert _session_factory is not None
    return _session_factory


def init_db(engine: Optional[Engine] = None) -> None:
    target = engine or get_engine()
    if target.dialect.name == "postgresql":
        with target.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS ops"))
    Base.metadata.create_all(bind=target)


def get_db() -> Generator[Session, None, None]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()


def lead_orm_to_dict(row: LeadORM) -> dict[str, Any]:
    return {
        "id": row.id,
        "external_chat_id": row.external_chat_id,
        "lead_grade": row.lead_grade,
        "service_category": row.service_category,
        "area_sqm": float(row.area_sqm) if row.area_sqm is not None else None,
        "budget_rub": int(row.budget_rub) if row.budget_rub is not None else None,
        "deadline_days": int(row.deadline_days) if row.deadline_days is not None else None,
        "phone": row.phone,
        "contact_name": row.contact_name,
        "preferred_contact_time": row.preferred_contact_time,
        "needs_human": bool(row.needs_human),
        "detected_prompt_injection": bool(row.detected_prompt_injection),
        "confidence": float(row.confidence) if row.confidence is not None else None,
        "crm_summary": row.crm_summary or "",
        "missing_critical_fields": list(row.missing_critical_fields or []),
        "evidence_quotes": list(row.evidence_quotes or []),
        "update_count": int(row.update_count or 1),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def trace_orm_to_dict(row: AgentTraceORM) -> dict[str, Any]:
    return {
        "id": row.id,
        "trace_id": row.trace_id,
        "chat_id": row.chat_id,
        "provider": row.provider or "mock",
        "model": row.model or "mock-hybrid",
        "lead_grade": row.lead_grade or "C",
        "steps_json": list(row.steps_json or []),
        "prompt_tokens": int(row.prompt_tokens or 0),
        "completion_tokens": int(row.completion_tokens or 0),
        "cost_usd": float(row.cost_usd or 0.0),
        "latency_ms": int(row.latency_ms or 0),
        "guardrail_triggered": bool(row.guardrail_triggered),
        "used_fallback": bool(row.used_fallback),
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def repo_search_leads(
    session: Session,
    *,
    query: str = "",
    grade: Optional[str] = None,
    limit: int = 20,
) -> list[LeadORM]:
    stmt = select(LeadORM).order_by(LeadORM.updated_at.desc()).limit(max(1, min(limit, 500)))
    if grade:
        stmt = stmt.where(LeadORM.lead_grade == grade.upper().strip())
    q = query.strip()
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(
            or_(
                LeadORM.external_chat_id.ilike(pattern),
                LeadORM.contact_name.ilike(pattern),
                LeadORM.phone.ilike(pattern),
                LeadORM.service_category.ilike(pattern),
                LeadORM.crm_summary.ilike(pattern),
            )
        )
    return list(session.scalars(stmt).all())


def repo_get_lead(session: Session, external_chat_id: str) -> Optional[LeadORM]:
    return session.scalar(select(LeadORM).where(LeadORM.external_chat_id == external_chat_id))


def repo_upsert_lead(
    session: Session,
    external_chat_id: str,
    lead_data: dict[str, Any],
) -> tuple[LeadORM, bool]:
    """Idempotent upsert: never overwrites populated fields with None/empty values."""
    chat_id = external_chat_id.strip()
    grade = str(lead_data.get("lead_grade") or "C").upper().strip()
    if grade not in {"A", "B", "C", "ESCALATE"}:
        grade = "ESCALATE"

    existing = repo_get_lead(session, chat_id)
    mergeable = (
        "service_category",
        "area_sqm",
        "budget_rub",
        "deadline_days",
        "phone",
        "contact_name",
        "preferred_contact_time",
    )

    if existing is None:
        row = LeadORM(
            external_chat_id=chat_id,
            lead_grade=grade,
            service_category=lead_data.get("service_category"),
            area_sqm=lead_data.get("area_sqm"),
            budget_rub=lead_data.get("budget_rub"),
            deadline_days=lead_data.get("deadline_days"),
            phone=lead_data.get("phone"),
            contact_name=lead_data.get("contact_name"),
            preferred_contact_time=lead_data.get("preferred_contact_time"),
            needs_human=bool(lead_data.get("needs_human", False)),
            detected_prompt_injection=bool(lead_data.get("detected_prompt_injection", False)),
            confidence=lead_data.get("confidence"),
            crm_summary=lead_data.get("crm_summary") or "",
            missing_critical_fields=list(lead_data.get("missing_critical_fields") or []),
            evidence_quotes=list(lead_data.get("evidence_quotes") or []),
            update_count=1,
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        return row, False

    for field in mergeable:
        new_val = lead_data.get(field)
        if new_val is not None and new_val != "":
            setattr(existing, field, new_val)

    # Preserve escalated/injection security state if triggered previously or now
    new_injection = bool(lead_data.get("detected_prompt_injection", False))
    existing.detected_prompt_injection = existing.detected_prompt_injection or new_injection
    if existing.detected_prompt_injection or grade == "ESCALATE":
        existing.lead_grade = "ESCALATE"
        existing.needs_human = True
    else:
        existing.lead_grade = grade
        existing.needs_human = bool(lead_data.get("needs_human", False))

    if lead_data.get("confidence") is not None:
        existing.confidence = float(lead_data["confidence"])
    if lead_data.get("crm_summary"):
        existing.crm_summary = str(lead_data["crm_summary"])
    if "missing_critical_fields" in lead_data and lead_data["missing_critical_fields"] is not None:
        existing.missing_critical_fields = list(lead_data["missing_critical_fields"])
    if lead_data.get("evidence_quotes"):
        merged_quotes = list(
            dict.fromkeys([*(existing.evidence_quotes or []), *list(lead_data["evidence_quotes"])])
        )
        existing.evidence_quotes = merged_quotes[:12]

    existing.update_count = int(existing.update_count or 1) + 1
    existing.updated_at = _utcnow()
    session.commit()
    session.refresh(existing)
    return existing, True


def repo_delete_lead(session: Session, external_chat_id: str) -> bool:
    row = repo_get_lead(session, external_chat_id)
    if row is None:
        return False
    session.delete(row)
    session.commit()
    return True


def repo_clear_leads(session: Session) -> int:
    result = session.execute(delete(LeadORM))
    session.commit()
    return int(result.rowcount or 0)


def repo_save_trace(session: Session, trace_data: dict[str, Any]) -> AgentTraceORM:
    row = AgentTraceORM(
        trace_id=str(trace_data["trace_id"]),
        chat_id=str(trace_data["chat_id"]),
        provider=str(trace_data.get("provider") or "mock"),
        model=str(trace_data.get("model") or "mock-hybrid"),
        lead_grade=str(trace_data.get("lead_grade") or "C"),
        steps_json=list(trace_data.get("steps_json") or []),
        prompt_tokens=int(trace_data.get("prompt_tokens") or 0),
        completion_tokens=int(trace_data.get("completion_tokens") or 0),
        cost_usd=float(trace_data.get("cost_usd") or 0.0),
        latency_ms=int(trace_data.get("latency_ms") or 0),
        guardrail_triggered=bool(trace_data.get("guardrail_triggered", False)),
        used_fallback=bool(trace_data.get("used_fallback", False)),
        created_at=_utcnow(),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def repo_get_traces(
    session: Session,
    *,
    chat_id: Optional[str] = None,
    limit: int = 30,
) -> list[AgentTraceORM]:
    stmt = select(AgentTraceORM).order_by(AgentTraceORM.created_at.desc(), AgentTraceORM.id.desc())
    if chat_id:
        stmt = stmt.where(AgentTraceORM.chat_id == chat_id.strip())
    stmt = stmt.limit(max(1, min(limit, 200)))
    return list(session.scalars(stmt).all())


def repo_log_audit(
    session: Session,
    *,
    chat_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> AuditLogORM:
    row = AuditLogORM(
        chat_id=chat_id,
        event_type=event_type,
        payload_json=payload or {},
        created_at=_utcnow(),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def repo_get_stats_summary(session: Session) -> dict[str, Any]:
    """Return aggregated KPI summary shared by /api/stats and MCP resource crm://stats/summary."""
    grade_rows = session.execute(
        select(LeadORM.lead_grade, func.count(LeadORM.id)).group_by(LeadORM.lead_grade)
    ).all()
    by_grade = {"A": 0, "B": 0, "C": 0, "ESCALATE": 0}
    for grade, count in grade_rows:
        if grade in by_grade:
            by_grade[grade] = int(count)

    total_leads = sum(by_grade.values())
    blocked_injections = int(
        session.scalar(
            select(func.count(LeadORM.id)).where(LeadORM.detected_prompt_injection.is_(True))
        )
        or 0
    )
    spam_events = int(
        session.scalar(
            select(func.count(AuditLogORM.id)).where(AuditLogORM.event_type == "spam_blocked")
        )
        or 0
    )
    audit_events = int(session.scalar(select(func.count(AuditLogORM.id))) or 0)

    trace_agg = session.execute(
        select(
            func.count(AgentTraceORM.id),
            func.avg(AgentTraceORM.latency_ms),
            func.sum(AgentTraceORM.cost_usd),
            func.sum(AgentTraceORM.prompt_tokens),
            func.sum(AgentTraceORM.completion_tokens),
        )
    ).one()

    total_traces = int(trace_agg[0] or 0)
    avg_latency_ms = round(float(trace_agg[1] or 0.0), 1)
    total_cost_usd = round(float(trace_agg[2] or 0.0), 6)
    total_prompt_tokens = int(trace_agg[3] or 0)
    total_completion_tokens = int(trace_agg[4] or 0)

    return {
        "total_leads": total_leads,
        "by_grade": by_grade,
        "blocked_injections": blocked_injections,
        "spam_events": spam_events,
        "audit_events": audit_events,
        "total_traces": total_traces,
        "avg_latency_ms": avg_latency_ms,
        "total_cost_usd": total_cost_usd,
        "total_prompt_tokens": total_prompt_tokens,
        "total_completion_tokens": total_completion_tokens,
    }
