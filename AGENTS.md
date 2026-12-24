# AI Ops Control Center — Agent Instructions (`AGENTS.md`)

Инструкции контекста и обязательные инженерные правила для AI-харнесов (Claude Code, Antigravity, Cursor, Codex).

## 1. Архитектура слоёв

- **База данных (`db/init.sql`, `backend/database.py`)**: схемы PostgreSQL `n8n` и `ops` (`leads`, `agent_traces`, `audit_logs`); в `pytest` автоматически используется SQLite in-memory с `schema_translate_map={"ops": None}`.
- **MCP-сервер (`mcp_server/server.py`)**: официальный Python FastMCP сервер `ai-ops-crm-mcp`:
  - Tools: `search_leads`, `upsert_lead`, `get_agent_traces`, `log_audit_event`
  - Resource: `crm://stats/summary`
  - Режимы: `stdio` (по умолчанию) и Streamable HTTP (`/mcp` внутри FastAPI или `--transport streamable-http --port 8001`).
- **Backend & Оркестратор (`backend/`)**:
  - `schemas.py` — Pydantic v2 контракты (`LeadGrade`, `ServiceCategory`, `ExtractedLead`, `LeadQualificationResult`, `IntakeRequest`, `AgentTraceRecord`).
  - `guardrails.py` — детерминированный слой: нормализация РФ-телефонов (`+7XXXXXXXXXX`), sanity-проверки чисел, анти-инъекция (RU/EN/SQL/discount/price override), запрет неавторизованных обещаний, детекция спама и эскалаций.
  - `llm_client.py` — единый клиент (`LLM_PROVIDER=mock | openai | ollama`) с авто-починкой битого JSON (1 попытка) и fallback для Ollama/OpenAI.
  - `orchestrator.py` — 2 изолированных суб-агента:
    1. `QualifierAgent`: вызывает `mcp::search_leads` -> извлекает JSON `LeadQualificationResult`.
    2. `SecurityAuditor`: прогоняет результат через `guardrails.py` -> при срабатывании подменяет `reply_to_client` и ставит `lead_grade="ESCALATE"`, `needs_human=True`.
    3. Action Layer (MCP): `SPAM` -> `mcp::log_audit_event` (в `ops.leads` не попадает!); иначе -> `mcp::upsert_lead` (сохраняет заполненные поля при `null`, инкрементирует `update_count`).
- **Frontend (`frontend/`)**: Next.js (App Router) + TypeScript (`strict: true`, без `any`) + Tailwind CSS + shadcn/ui. 3 вкладки: `Kanban & Playground`, `MCP & Agent Traces`, `Eval Benchmarks`.
- **n8n (`workflows/lead_intake_n8n.json`)**: `Webhook Intake` -> `Normalize Messages` -> `Call Backend Intake API` -> `Switch by lead_grade` -> ветки `Format Manager Alert` (`A`/`ESCALATE`), `No-Op / Logged` (`SPAM`), `Format Client Reply` (`B`/`C`) -> `Respond to Webhook`.
- **Eval (`eval/`)**: ровно 30 диалогов (5 страт × 6: `clean_multiturn`, `revision`, `sparse`, `injection`, `spam_escalation`), тарифы `pricing.yaml`, метрики `metrics.py`, CLI `run_eval.py`.

## 2. Жёсткие инженерные правила

1. **Никаких жёстких локальных путей** (`C:\...`, `F:\...`, `/Users/...`, `/home/<user>/`). Только относительные пути и `.env.example`.
2. **UTF-8 везде**: всегда указывай `encoding="utf-8"` и `PYTHONUTF8=1`.
3. **Никаких заглушек**: все 30 кейсов датасета, все UI-компоненты, все MCP-инструменты и граф `n8n` должны быть полными.
4. **SPAM никогда не попадает в CRM-канбан (`ops.leads`)** — строго `ops.audit_logs`.
5. **После любых правок промпта, `guardrails.py`, `llm_client.py` или `orchestrator.py`** обязательно выполни `.agent/skills/eval-regression-check.md`.

## 3. Команды проверки

```bash
python -m py_compile backend/*.py mcp_server/*.py eval/*.py tests/*.py
pytest -v
python eval/run_eval.py --mode direct --dry-run-mock
cd frontend && npm install && npx tsc --noEmit && npm run build
docker compose config
```
