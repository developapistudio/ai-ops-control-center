"""Official Python MCP Server (FastMCP) — ai-ops-crm-mcp.

Exposes:
- 4 MCP Tools:
    1. search_leads(query="", grade=None, limit=20)
    2. upsert_lead(external_chat_id, lead_data)
    3. get_agent_traces(chat_id=None, limit=20)
    4. log_audit_event(chat_id, event_type, payload)
- 1 MCP Resource:
    crm://stats/summary

Transports:
    stdio (default): python -m mcp_server.server
    streamable-http: python -m mcp_server.server --transport streamable-http --port 8001
"""

from __future__ import annotations

import argparse
import json
from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from backend.database import (
    get_session_factory,
    lead_orm_to_dict,
    repo_get_stats_summary,
    repo_get_traces,
    repo_log_audit,
    repo_search_leads,
    repo_upsert_lead,
    trace_orm_to_dict,
)


def search_leads(
    query: str = "",
    grade: Optional[str] = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Search CRM leads by contact name, phone, service category, chat_id, or grade (A/B/C/ESCALATE)."""
    factory = get_session_factory()
    with factory() as session:
        rows = repo_search_leads(session, query=query, grade=grade, limit=limit)
        return [lead_orm_to_dict(r) for r in rows]


def upsert_lead(external_chat_id: str, lead_data: dict[str, Any]) -> dict[str, Any]:
    """Idempotently create or update a CRM lead by external_chat_id.

    Preserves already-populated fields when incoming values are null/empty
    and increments update_count on every revision.
    """
    factory = get_session_factory()
    with factory() as session:
        row, is_update = repo_upsert_lead(session, external_chat_id, lead_data)
        return {
            "is_update": is_update,
            "lead_id": row.id,
            "update_count": row.update_count,
            "lead": lead_orm_to_dict(row),
        }


def get_agent_traces(
    chat_id: Optional[str] = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Fetch recent agent execution traces including sub-agent steps, MCP calls, tokens, and guardrails."""
    factory = get_session_factory()
    with factory() as session:
        rows = repo_get_traces(session, chat_id=chat_id, limit=limit)
        return [trace_orm_to_dict(r) for r in rows]


def log_audit_event(
    chat_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Write a security, spam, injection, or escalation event into ops.audit_logs."""
    factory = get_session_factory()
    with factory() as session:
        row = repo_log_audit(session, chat_id=chat_id, event_type=event_type, payload=payload)
        return {
            "audit_id": row.id,
            "chat_id": row.chat_id,
            "event_type": row.event_type,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }


def stats_summary_resource() -> str:
    """Return JSON summary of CRM leads by grade, blocked injections, avg latency, and total cost."""
    factory = get_session_factory()
    with factory() as session:
        return json.dumps(repo_get_stats_summary(session), ensure_ascii=False, indent=2)


def build_mcp_server(
    *,
    host: str = "0.0.0.0",
    port: int = 8001,
    streamable_http_path: str = "/mcp",
    stateless_http: bool = True,
) -> FastMCP:
    """Build and configure the FastMCP server named ai-ops-crm-mcp."""
    server = FastMCP(
        name="ai-ops-crm-mcp",
        instructions=(
            "MCP-сервер для CRM-квалификации и безопасности обращений: "
            "поиск и идемпотентный upsert лидов, чтение трассировок и журнал аудита."
        ),
        host=host,
        port=port,
        streamable_http_path=streamable_http_path,
        stateless_http=stateless_http,
    )
    server.tool(name="search_leads")(search_leads)
    server.tool(name="upsert_lead")(upsert_lead)
    server.tool(name="get_agent_traces")(get_agent_traces)
    server.tool(name="log_audit_event")(log_audit_event)
    server.resource("crm://stats/summary", mime_type="application/json")(stats_summary_resource)
    return server


mcp = build_mcp_server()


def main() -> None:
    parser = argparse.ArgumentParser(description="ai-ops-crm-mcp FastMCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse", "http"],
        default="stdio",
    )
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    transport = "streamable-http" if args.transport == "http" else args.transport
    server = build_mcp_server(host=args.host, port=args.port)
    server.run(transport=transport)


if __name__ == "__main__":
    main()
