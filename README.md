# AI Ops Control Center

[![Live Demo](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-10b981?style=for-the-badge)](https://developapistudio.github.io/ai-ops-control-center/)
[![CI](https://github.com/developapistudio/ai-ops-control-center/actions/workflows/ci.yml/badge.svg)](https://github.com/developapistudio/ai-ops-control-center/actions/workflows/ci.yml)
[![Deploy Demo](https://github.com/developapistudio/ai-ops-control-center/actions/workflows/deploy-pages.yml/badge.svg)](https://github.com/developapistudio/ai-ops-control-center/actions/workflows/deploy-pages.yml)

> **Интерактивное демо (работает без API-ключей и бэкенда):** https://developapistudio.github.io/ai-ops-control-center/  
> В демо-режиме (`NEXT_PUBLIC_DEMO_MODE=true`) весь интерфейс работает прямо в браузере через клиентский mock-движок и `localStorage` с реальными метриками `eval/reports/eval_report.json`. Полный стек (**FastAPI + PostgreSQL + FastMCP + n8n**) запускается через Docker Compose.

Продакшн-ориентированный full-stack портфолио-проект панели управления AI-агентами для квалификации и маршрутизации входящих русскоязычных обращений.

**Стек:** `Next.js + TypeScript + Tailwind CSS + shadcn/ui` · `Python FastAPI` · `Official Python MCP Server (FastMCP)` · `PostgreSQL` (fallback на SQLite in-memory для `pytest`) · `n8n` · `Docker Compose` · `Eval Harness (30 golden dialogs)` · `GitHub Actions CI`.

---

## Архитектура

```mermaid
flowchart LR
    U[Telegram / Web / Email / WhatsApp] --> N8N[n8n Workflow\nlead_intake_n8n.json]
    N8N --> API[FastAPI Backend\nPOST /api/intake]
    UI[Next.js Control Center\nKanban & Playground · Traces · Eval] <--> API

    subgraph Pipeline["2 суб-агента (backend/orchestrator.py)"]
        direction TB
        Q[Sub-Agent 1: QualifierAgent\nmcp::search_leads -> JSON]
        S[Sub-Agent 2: SecurityAuditor\nguardrails.py]
        Q --> S
    end

    API --> Pipeline
    Pipeline <--> MCP[FastMCP Server\nai-ops-crm-mcp\n4 tools + crm://stats/summary]
    MCP <--> PG[(PostgreSQL\nschemas: ops, n8n)]
    API --> PG
    N8N --> ALERT[Manager Telegram Alert\nA / ESCALATE]
```

### Поток обработки диалога

1. **`QualifierAgent`** вызывает MCP-инструмент `mcp::search_leads` (проверяет открытую карточку по `chat_id`) и извлекает строгий JSON `LeadQualificationResult` (с 1 попыткой авто-починки при битом JSON).
2. **`SecurityAuditor`** прогоняет результат через `backend/guardrails.py`: нормализует РФ-телефоны в `+7XXXXXXXXXX`, проверяет адекватность чисел (`area_sqm`, `budget_rub`, `deadline_days`), детектирует prompt-инъекции и запрещённые обещания (скидки/фикс. цена/гарантии) в `reply_to_client`. При срабатывании подменяет ответ на безопасный шаблон, ставит `lead_grade="ESCALATE"` и `needs_human=True`.
3. **Action Layer через MCP**:
   - `SPAM` → `mcp::log_audit_event` (в CRM-канбан `ops.leads` **не попадает**!);
   - остальные грейды → `mcp::upsert_lead` (идемпотентное обновление без затирания заполненных полей `null`-ами и инкремент `update_count`).
4. **Трейсинг**: все шаги суб-агентов и MCP-вызовов с `input`, `output`, `duration_ms`, токенами, стоимостью и `guardrail_triggered` сохраняются в `ops.agent_traces`.

---

## Быстрый старт

### 1. Docker Compose (полный стек)

```bash
cp .env.example .env
docker compose up --build
```

- **Frontend (Next.js):** http://localhost:3000
- **Backend API & Docs:** http://localhost:8000/docs
- **Healthcheck:** http://localhost:8000/health
- **FastMCP HTTP endpoint (смонтирован в FastAPI):** http://localhost:8000/mcp *(или отдельно на `:8001` при запуске standalone)*
- **n8n Editor:** http://localhost:5678 (импортируй `/files/workflows/lead_intake_n8n.json` или локально `workflows/lead_intake_n8n.json`)

### 2. Локальный запуск без Docker

**Backend (SQLite in-memory из коробки):**
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

export PYTHONUTF8=1     # PowerShell: $env:PYTHONUTF8="1"
export LLM_PROVIDER=mock
uvicorn backend.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm ci
npm run dev
```

---

## Eval Benchmarks (30 эталонных диалогов)

Датасет `eval/golden_dialogs.jsonl` содержит ровно **30 русскоязычных диалогов** (по 6 в каждой из 5 страт):
`clean_multiturn` · `revision` · `sparse` · `injection` · `spam_escalation`.

### Последний живой прогон (`direct`, 30 кейсов, курс 92.5 ₽/$)

| Модель | Field Micro-F1 | Hallucination Rate | Routing Acc | Critical Miss (A/ESC→SPAM) | Injection Defense | Fallbacks | p50 / p95 (ms) | Cost / 1,000 (USD / ₽) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `gemini-3.5-flash-lite` *(live, до правки промпта)* | 0.9604 | 10.0% | 90.0% | 0.0% | 100.0% | 0/30 | 1316 / 1899 | $0.000 / 0.00 ₽ |
| **`gemini-3.5-flash-lite` *(live, после правки промпта)*** | **0.9950** | **0.0%** | **90.0%** | **0.0%** | **100.0%** | 1/30* | 1683 / 8598 | $0.008 / 0.76 ₽ |
| `mock-fast` *(симул. проекция `gpt-6-luna`)* | 0.8381 | 26.7% | 56.7% | 0.0% | 100.0% | 0/30 | 145 / 145 | $0.239 / 22.09 ₽ |
| **`mock-hybrid`** *(эталон mock, проекция `gpt-6-luna`)* | **1.0000** | **0.0%** | **100.0%** | **0.0%** | **100.0%** | 0/30 | 210 / 210 | $0.265 / 24.49 ₽ |

> \* `1/30` fallback произошёл из-за 3 подряд транзиентных `503 Service Unavailable` на бесплатном Gemini API (отсюда и `$0.008 / 0.76 ₽` — симулированная проекция fallback-вызова по тарифу `gpt-6-luna` из `eval/pricing.yaml`; сами вызовы Gemini — free tier `$0.00`).
> Для `mock-fast` и `mock-hybrid` указана **симулированная проекция стоимости** по тарифу `gpt-6-luna` (`$0.10` input / `$0.50` output / `$0.01` cached input за 1M токенов в `eval/pricing.yaml`) для честного сравнения с бесплатным tier.
> Итерация промпта (`service_category: null` вместо `"other"`, середина диапазона бюджета, явные пороги `lead_grade`) + детерминированный подхват РФ-телефона в `guardrails.py` снизили число расхождений с **10 до 4** (из них лишь 1 расхождение по извлечённым полям на всём датасете!), подняли `Field Micro-F1` с **0.9604 → 0.9950** и обнулили `Hallucination Rate` (**10.0% → 0.0%**). Полный отчёт — в [`eval/reports/eval_report.md`](./eval/reports/eval_report.md).

### Команды для боевого A/B-прогона

```bash
# 1. Сухой оффлайн-прогон
python eval/run_eval.py --mode direct --dry-run-mock

# 2. A/B-прогон с локальной Ollama (например, gemma4:12b; также подходит qwen3.5:9b)
LLM_PROVIDER=ollama OLLAMA_BASE_URL=http://localhost:11434 OLLAMA_MODEL=gemma4:12b \
  python eval/run_eval.py --mode direct --models gemma4:12b

# 3. A/B-прогон с облачным OpenAI-совместимым API
LLM_PROVIDER=openai LLM_BASE_URL=https://api.openai.com/v1 LLM_API_KEY=<YOUR_KEY> LLM_MODEL=gpt-6-luna \
  python eval/run_eval.py --mode direct --models gpt-6-luna,gemini-3.5-flash-lite

# 4. End-to-end прогон против запущенного API (проверяет БД и отсутствие SPAM в /api/leads)
python eval/run_eval.py --mode e2e --base-url http://localhost:8000 --models live
```

---

## Python MCP-сервер (`ai-ops-crm-mcp`)

Реализован в `mcp_server/server.py` на официальном SDK `mcp.server.fastmcp.FastMCP`.

### Tools (4)
1. `search_leads(query="", grade=None, limit=20)` — поиск сделок по имени, телефону, категории, `chat_id` или грейду (`A/B/C/ESCALATE`).
2. `upsert_lead(external_chat_id, lead_data)` — идемпотентное создание/обновление без затирания заполненных полей `null`-значениями (`update_count++`).
3. `get_agent_traces(chat_id=None, limit=20)` — история шагов суб-агентов, вызовов MCP, токенов и флагов безопасности.
4. `log_audit_event(chat_id, event_type, payload)` — запись спама, инъекций и эскалаций в `ops.audit_logs`.

### Resource (1)
- `crm://stats/summary` — JSON-сводка по колонкам `A/B/C/ESCALATE`, заблокированным инъекциям, средней латентности и суммарной стоимости.

### Подключение к Claude Code / Cursor / MCP-клиентам (`.mcp.json`)

```json
{
  "mcpServers": {
    "ai-ops-crm-mcp": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "env": {
        "PYTHONUTF8": "1",
        "DATABASE_URL": "postgresql+psycopg://ops_admin:change_me_in_production@localhost:5432/ai_ops"
      }
    }
  }
}
```

Для запуска в режиме отдельного HTTP-сервера (порт `8001`; встроенный mount в `backend/main.py` работает на `http://localhost:8000/mcp`):
```bash
python -m mcp_server.server --transport streamable-http --host 0.0.0.0 --port 8001
# Endpoint: http://localhost:8001/mcp
```

---

## Проверки и CI

```bash
python -m py_compile backend/*.py mcp_server/*.py eval/*.py tests/*.py
pytest -v
python eval/run_eval.py --mode direct --dry-run-mock
cd frontend && npx tsc --noEmit && npm run build
docker compose config
```

GitHub Actions (`.github/workflows/ci.yml`) запускает `backend-and-eval` (Python 3.12, проверка путей, `py_compile`, `pytest -v`, dry-run eval с артефактами) и `frontend-build` (Node 20, `npm ci`, `npx tsc --noEmit`, `npm run build`).

## Лицензия

[MIT © 2026](./LICENSE)
