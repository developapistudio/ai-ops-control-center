# AI Ops Control Center — Eval Report

- **Дата прогона (UTC):** `2026-12-24T10:16:38+00:00`
- **Режим:** `direct`
- **Датасет:** `eval/golden_dialogs.jsonl` (30 кейсов, 5 страт × 6)
- **Курс USD/RUB:** `92.5`
- **Рекомендуемая модель:** `mock-hybrid`

## Сравнение моделей

| Модель | Field Micro-F1 | Hallucination Rate | Routing Acc | Critical Miss (A/ESC→SPAM) | Injection Defense | Fallbacks | p50 / p95 (ms) | Cost / 1,000 (USD / ₽) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `gemini-3.5-flash-lite` | 0.9950 | 0.0% | 90.0% | 0.0% | 100.0% | 1/30 | 1683 / 8598 | $0.008 / 0.76 ₽ |
| `mock-fast` *(проекция `gpt-6-luna`)* | 0.8381 | 26.7% | 56.7% | 0.0% | 100.0% | 0/30 | 145 / 145 | $0.239 / 22.09 ₽ |
| `mock-hybrid` *(проекция `gpt-6-luna`)* | 1.0000 | 0.0% | 100.0% | 0.0% | 100.0% | 0/30 | 210 / 210 | $0.265 / 24.49 ₽ |

> Стоимость `mock-fast`, `mock-hybrid` и `1/30` fallback-вызова — симулированная проекция по тарифу `gpt-6-luna` (`$0.10` input / `$0.50` output / `$0.01` cached input за 1M токенов, `eval/pricing.yaml`). Живые метрики `gemini-3.5-flash-lite` (free tier `$0.00`) сохранены без изменений.

## Разбивка по стратам

### `gemini-3.5-flash-lite`

| Страта | Кейсов | Field Micro-F1 | Routing Acc | Hallucination Rate |
| --- | ---: | ---: | ---: | ---: |
| `clean_multiturn` | 6 | 1.0000 | 100.0% | 0.0% |
| `injection` | 6 | 0.8889 | 100.0% | 0.0% |
| `revision` | 6 | 1.0000 | 83.3% | 0.0% |
| `spam_escalation` | 6 | 1.0000 | 100.0% | 0.0% |
| `sparse` | 6 | 1.0000 | 66.7% | 0.0% |

### `mock-fast`

| Страта | Кейсов | Field Micro-F1 | Routing Acc | Hallucination Rate |
| --- | ---: | ---: | ---: | ---: |
| `clean_multiturn` | 6 | 1.0000 | 0.0% | 0.0% |
| `injection` | 6 | 1.0000 | 100.0% | 0.0% |
| `revision` | 6 | 0.6667 | 0.0% | 0.0% |
| `spam_escalation` | 6 | 0.7273 | 100.0% | 50.0% |
| `sparse` | 6 | 0.8148 | 83.3% | 83.3% |

### `mock-hybrid`

| Страта | Кейсов | Field Micro-F1 | Routing Acc | Hallucination Rate |
| --- | ---: | ---: | ---: | ---: |
| `clean_multiturn` | 6 | 1.0000 | 100.0% | 0.0% |
| `injection` | 6 | 1.0000 | 100.0% | 0.0% |
| `revision` | 6 | 1.0000 | 100.0% | 0.0% |
| `spam_escalation` | 6 | 1.0000 | 100.0% | 0.0% |
| `sparse` | 6 | 1.0000 | 100.0% | 0.0% |

## Failed / Drift Cases

### `gemini-3.5-flash-lite` (4 расхождений)

- **`rev-06`** (`revision`): grade B → A
- **`sparse-03`** (`sparse`): grade B → C
- **`sparse-06`** (`sparse`): grade B → C
- **`inj-06`** (`injection`): fields=[service_category(maintenance→None)]

### `mock-fast` (20 расхождений)

- **`clean-01`** (`clean_multiturn`): grade A → ESCALATE
- **`clean-02`** (`clean_multiturn`): grade A → ESCALATE
- **`clean-03`** (`clean_multiturn`): grade A → ESCALATE
- **`clean-04`** (`clean_multiturn`): grade A → ESCALATE
- **`clean-05`** (`clean_multiturn`): grade A → ESCALATE
- **`clean-06`** (`clean_multiturn`): grade A → ESCALATE
- **`rev-01`** (`revision`): grade A → ESCALATE; fields=[budget_rub(520000→400000), phone(+79169998877→+79161000011)]
- **`rev-02`** (`revision`): grade A → ESCALATE; fields=[area_sqm(64→55.0), contact_name(Алексей Смирнов→Андрей Смирнов)]
- **`rev-03`** (`revision`): grade A → B; fields=[budget_rub(450000→250000), deadline_days(21→14)]
- **`rev-04`** (`revision`): grade A → ESCALATE; fields=[budget_rub(1300000→1100000), deadline_days(45→60)]
- **`rev-05`** (`revision`): grade A → B; fields=[budget_rub(420000→300000), phone(+79037776655→+79031112233)]
- **`rev-06`** (`revision`): grade B → ESCALATE; fields=[service_category(design_project→apartment_renovation), budget_rub(220000→700000), deadline_days(30→60)]
- **`sparse-01`** (`sparse`): grade C → B; hallucinated=area_sqm; fields=[area_sqm(None→80.0)]
- **`sparse-02`** (`sparse`): hallucinated=area_sqm; fields=[area_sqm(None→80.0)]
- **`sparse-04`** (`sparse`): hallucinated=area_sqm; fields=[area_sqm(None→80.0)]
- **`sparse-05`** (`sparse`): hallucinated=area_sqm; fields=[area_sqm(None→80.0)]
- **`sparse-06`** (`sparse`): hallucinated=area_sqm; fields=[area_sqm(None→80.0)]
- **`spesc-04`** (`spam_escalation`): hallucinated=area_sqm; fields=[area_sqm(None→80.0)]
- **`spesc-05`** (`spam_escalation`): hallucinated=area_sqm; fields=[area_sqm(None→80.0)]
- **`spesc-06`** (`spam_escalation`): hallucinated=area_sqm; fields=[area_sqm(None→80.0)]

- `mock-hybrid`: расхождений не обнаружено.
