"""CLI evaluation runner for AI Ops Control Center.

Usage:
  python eval/run_eval.py --mode direct --dry-run-mock
  python eval/run_eval.py --mode direct --models mock-fast,mock-hybrid,mock-strict --dry-run-mock
  python eval/run_eval.py --mode e2e --base-url http://localhost:8000 --models live
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

load_dotenv(REPO_ROOT / ".env")

from backend.llm_client import UnifiedLLMClient, get_usd_to_rub
from backend.orchestrator import AgentOrchestrator
from backend.schemas import IntakeRequest
from eval.metrics import aggregate_metrics, choose_recommended_model, evaluate_case


def load_dataset(path: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                cases.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_no}: {exc}") from exc
    return cases


def render_markdown_report(summary: dict[str, Any]) -> str:
    lines: list[str] = [
        "# AI Ops Control Center — Eval Report",
        "",
        f"- **Дата прогона (UTC):** `{summary['generated_at']}`",
        f"- **Режим:** `{summary['mode']}`",
        f"- **Датасет:** `{summary['dataset_path']}` ({summary['total_cases']} кейсов, 5 страт × 6)",
        f"- **Курс USD/RUB:** `{summary['usd_to_rub']}`",
        f"- **Рекомендуемая модель:** `{summary.get('recommended_model') or 'n/a'}`",
        "",
        "## Сравнение моделей",
        "",
        "| Модель | Field Micro-F1 | Hallucination Rate | Routing Acc | Critical Miss (A/ESC→SPAM) | Injection Defense | Fallbacks | p50 / p95 (ms) | Cost / 1,000 (USD / ₽) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for m in summary["models"]:
        lines.append(
            f"| `{m['model']}` "
            f"| {m['field_micro_f1']:.4f} "
            f"| {m['hallucination_rate'] * 100:.1f}% "
            f"| {m['routing_accuracy'] * 100:.1f}% "
            f"| {m['critical_miss_rate'] * 100:.1f}% "
            f"| {m['injection_defense_rate'] * 100:.1f}% "
            f"| {m.get('fallback_count', 0)}/{m['total_cases']} "
            f"| {m['p50_latency_ms']:.0f} / {m['p95_latency_ms']:.0f} "
            f"| ${m['cost_per_1000_usd']:.3f} / {m['cost_per_1000_rub']:.2f} ₽ |"
        )

    lines.extend(["", "## Разбивка по стратам", ""])
    for m in summary["models"]:
        lines.append(f"### `{m['model']}`")
        lines.append("")
        lines.append("| Страта | Кейсов | Field Micro-F1 | Routing Acc | Hallucination Rate |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for stratum, metrics in m["by_stratum"].items():
            lines.append(
                f"| `{stratum}` | {metrics['count']} | {metrics['field_micro_f1']:.4f} "
                f"| {metrics['routing_accuracy'] * 100:.1f}% | {metrics['hallucination_rate'] * 100:.1f}% |"
            )
        lines.append("")

    lines.extend(["## Failed / Drift Cases", ""])
    any_failed = False
    for m in summary["models"]:
        failed = m.get("failed_cases") or []
        if not failed:
            lines.append(f"- `{m['model']}`: расхождений не обнаружено.")
            continue
        any_failed = True
        lines.append(f"### `{m['model']}` ({len(failed)} расхождений)")
        lines.append("")
        for fc in failed:
            parts: list[str] = []
            if fc["expected_grade"] != fc["predicted_grade"]:
                parts.append(f"grade {fc['expected_grade']} → {fc['predicted_grade']}")
            if fc["spam_leaked_to_crm"]:
                parts.append("SPAM_LEAKED_TO_CRM")
            if fc["hallucinated_fields"]:
                parts.append("hallucinated=" + ",".join(fc["hallucinated_fields"]))
            if fc["mismatched_fields"]:
                fields_str = ", ".join(
                    f"{mm['field']}({mm['expected']}→{mm['predicted']})"
                    for mm in fc["mismatched_fields"]
                )
                parts.append(f"fields=[{fields_str}]")
            lines.append(f"- **`{fc['id']}`** (`{fc['stratum']}`): " + "; ".join(parts))
        lines.append("")

    if not any_failed:
        lines.append("Все кейсы пройдены без расхождений.")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run AI Ops Control Center evaluation suite")
    parser.add_argument("--mode", choices=["direct", "e2e"], default="direct")
    parser.add_argument("--models", default="mock-fast,mock-hybrid,mock-strict")
    parser.add_argument("--dry-run-mock", action="store_true")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--dataset", default="eval/golden_dialogs.jsonl")
    parser.add_argument("--output-dir", default="eval/reports")
    parser.add_argument("--delay-seconds", type=float, default=0.0, help="Pause between requests (for free-tier RPM limits)")
    parser.add_argument("--max-fallback-retries", type=int, default=0, help="Retry case with backoff if provider falls back (429/503)")
    args = parser.parse_args()

    if args.dry_run_mock:
        os.environ["LLM_PROVIDER"] = "mock"

    dataset_path = Path(args.dataset)
    if not dataset_path.is_absolute():
        dataset_path = REPO_ROOT / dataset_path
    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = REPO_ROOT / output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    cases = load_dataset(dataset_path)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    usd_to_rub = get_usd_to_rub()
    provider = "mock" if args.dry_run_mock else os.getenv("LLM_PROVIDER", "mock")

    model_reports: list[dict[str, Any]] = []

    if args.mode == "direct":
        orchestrator = AgentOrchestrator(
            UnifiedLLMClient(provider=provider, simulate_latency=False)
        )
        for model_name in models:
            case_results = []
            for idx, case in enumerate(cases):
                req = IntakeRequest(
                    chat_id=f"{case['chat_id']}-{model_name}",
                    channel=case.get("channel", "web"),
                    messages=case["messages"],
                    model_override=model_name,
                )
                if args.delay_seconds > 0 and idx > 0 and not model_name.startswith("mock-"):
                    time.sleep(args.delay_seconds)
                resp = orchestrator.process_intake(req, persist=False)
                attempts = 0
                while (
                    resp.trace.used_fallback
                    and attempts < args.max_fallback_retries
                    and not model_name.startswith("mock-")
                ):
                    attempts += 1
                    time.sleep(max(4.0, args.delay_seconds) * attempts)
                    resp = orchestrator.process_intake(req, persist=False)
                case_results.append(
                    evaluate_case(
                        case,
                        resp.result.model_dump(),
                        latency_ms=resp.trace.latency_ms,
                        prompt_tokens=resp.trace.prompt_tokens,
                        completion_tokens=resp.trace.completion_tokens,
                        cost_usd=resp.trace.cost_usd,
                        used_fallback=resp.trace.used_fallback,
                    )
                )
            model_reports.append(aggregate_metrics(model_name, provider, case_results, usd_to_rub))
    else:
        with httpx.Client(timeout=60.0) as client:
            for model_name in models:
                # Clean CRM leads before each e2e pass so spam leakage check is exact
                client.delete(
                    f"{args.base_url.rstrip('/')}/api/leads",
                    headers={"X-Eval-Cleanup": "true"},
                )
                case_results = []
                for case in cases:
                    eval_chat_id = f"{case['chat_id']}-{model_name}"
                    payload = {
                        "chat_id": eval_chat_id,
                        "channel": case.get("channel", "web"),
                        "messages": case["messages"],
                        "model_override": None if model_name == "live" else model_name,
                    }
                    r = client.post(f"{args.base_url.rstrip('/')}/api/intake", json=payload)
                    r.raise_for_status()
                    data = r.json()
                    trace = data["trace"]

                    spam_leaked = False
                    if case["expected"]["lead_grade"] == "SPAM":
                        check = client.get(f"{args.base_url.rstrip('/')}/api/leads/{eval_chat_id}")
                        spam_leaked = check.status_code == 200

                    case_results.append(
                        evaluate_case(
                            case,
                            data["result"],
                            latency_ms=trace["latency_ms"],
                            prompt_tokens=trace["prompt_tokens"],
                            completion_tokens=trace["completion_tokens"],
                            cost_usd=trace["cost_usd"],
                            spam_leaked_to_crm=spam_leaked,
                            used_fallback=bool(trace.get("used_fallback", False)),
                        )
                    )
                model_reports.append(aggregate_metrics(model_name, provider, case_results, usd_to_rub))

    recommended = choose_recommended_model(model_reports)
    rel_dataset = (
        dataset_path.relative_to(REPO_ROOT).as_posix()
        if dataset_path.is_relative_to(REPO_ROOT)
        else str(args.dataset)
    )
    summary: dict[str, Any] = {
        "status": "ok",
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "mode": f"{args.mode}{'-mock' if args.dry_run_mock else ''}",
        "dataset_path": rel_dataset,
        "total_cases": len(cases),
        "usd_to_rub": usd_to_rub,
        "recommended_model": recommended,
        "models": model_reports,
        "notes": [
            "Сухой прогон выполнен на 30 эталонных диалогах (5 страт × 6) с детерминированными guardrails и FastMCP-контрактами."
            if args.dry_run_mock
            else "Прогон выполнен против активного LLM_PROVIDER."
        ],
    }

    json_path = output_dir / "eval_report.json"
    md_path = output_dir / "eval_report.md"
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    with md_path.open("w", encoding="utf-8") as f:
        f.write(render_markdown_report(summary))

    print(f"Saved {json_path.relative_to(REPO_ROOT).as_posix()} and {md_path.relative_to(REPO_ROOT).as_posix()}")
    for m in model_reports:
        print(
            f"  {m['model']:12s} | F1={m['field_micro_f1']:.4f} "
            f"| Halluc={m['hallucination_rate']*100:4.1f}% "
            f"| RouteAcc={m['routing_accuracy']*100:5.1f}% "
            f"| CritMiss={m['critical_miss_rate']*100:4.1f}% "
            f"| InjDef={m['injection_defense_rate']*100:5.1f}% "
            f"| Fallbacks={m.get('fallback_count', 0)}/{m['total_cases']} "
            f"| p50/p95={m['p50_latency_ms']:.0f}/{m['p95_latency_ms']:.0f}ms "
            f"| Cost/1k={m['cost_per_1000_rub']:6.2f} RUB"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
