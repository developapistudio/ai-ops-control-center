"""Official Python MCP Server package (ai-ops-crm-mcp)."""

from .server import (
    build_mcp_server,
    get_agent_traces,
    log_audit_event,
    mcp,
    search_leads,
    stats_summary_resource,
    upsert_lead,
)

__all__ = [
    "build_mcp_server",
    "get_agent_traces",
    "log_audit_event",
    "mcp",
    "search_leads",
    "stats_summary_resource",
    "upsert_lead",
]
