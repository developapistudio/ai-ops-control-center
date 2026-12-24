# CLAUDE.md — Указатель для Claude Code

Полные правила и контракты описаны в [`AGENTS.md`](./AGENTS.md).

## Быстрая карта проекта

- `db/init.sql` — схемы PostgreSQL `n8n` и `ops` (`leads`, `agent_traces`, `audit_logs`).
- `mcp_server/server.py` — FastMCP-сервер `ai-ops-crm-mcp` (4 tools: `search_leads`, `upsert_lead`, `get_agent_traces`, `log_audit_event` + resource `crm://stats/summary`).
- `backend/orchestrator.py` — `QualifierAgent -> SecurityAuditor -> MCP Action Layer` с полным трейсингом `steps_json`.
- `backend/main.py` — FastAPI (`/health`, `/api/intake`, `/api/leads`, `/api/leads/{chat_id}`, `/api/traces`, `/api/stats`, `/api/eval-report`, `/mcp`).
- `frontend/` — Next.js + TypeScript + Tailwind + shadcn/ui (3 вкладки: `Kanban & Playground`, `MCP & Agent Traces`, `Eval Benchmarks`).
- `workflows/lead_intake_n8n.json` — валидный импортируемый воркфлоу n8n.
- `eval/` — 30 эталонных русскоязычных диалогов (5 страт × 6) + CLI-бенчмарк.

## Команды

- Тесты: `pytest -v`
- Eval (dry-run): `python eval/run_eval.py --mode direct --dry-run-mock`
- Eval (e2e): `python eval/run_eval.py --mode e2e --base-url http://localhost:8000 --models live`
- MCP stdio: `python -m mcp_server.server`
- Backend: `uvicorn backend.main:app --reload --port 8000`
- Frontend: `cd frontend && npx tsc --noEmit && npm run build`
- Compose: `docker compose config` / `docker compose up --build`

## Обязательное правило

После правок промптов, `guardrails.py` или `orchestrator.py` запускай скилл [`.agent/skills/eval-regression-check.md`](./.agent/skills/eval-regression-check.md).
