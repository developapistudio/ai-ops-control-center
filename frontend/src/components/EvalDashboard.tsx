"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  Coins,
  Gauge,
  RefreshCw,
  ShieldCheck,
  Target,
  Trophy,
} from "lucide-react";
import { EvalSummary, formatPercent } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

interface EvalDashboardProps {
  report: EvalSummary | null;
  loading: boolean;
  onRefresh: () => void;
}

export function EvalDashboard({ report, loading, onRefresh }: EvalDashboardProps) {
  const [selectedModel, setSelectedModel] = useState<string | null>(null);

  if (!report || report.status === "empty" || report.models.length === 0) {
    return (
      <Card>
        <CardContent className="space-y-3 p-10 text-center text-xs text-muted-foreground">
          <p>Отчёт ещё не сгенерирован.</p>
          <pre className="mx-auto inline-block rounded-lg border border-border bg-slate-950/70 px-4 py-2 font-mono text-[11px] text-slate-200">
            python eval/run_eval.py --mode direct --dry-run-mock
          </pre>
          <div>
            <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}>
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Обновить
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  const active =
    report.models.find((m) => m.model === (selectedModel || report.recommended_model)) ||
    report.models[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold">
              Eval Benchmarks ({report.total_cases} диалогов, 5 страт × 6)
            </h2>
            <Badge variant="outline" className="font-mono">
              {report.mode}
            </Badge>
            {report.recommended_model && (
              <Badge variant="emerald">
                <Trophy className="h-3 w-3" />
                {report.recommended_model}
              </Badge>
            )}
          </div>
          <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
            {report.dataset_path} · {report.generated_at} · USD/RUB {report.usd_to_rub}
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}>
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Обновить отчёт
        </Button>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <KpiCard
          label="Field Micro-F1"
          value={active.field_micro_f1.toFixed(4)}
          ok={active.field_micro_f1 >= 0.85}
          icon={<Target className="h-3.5 w-3.5" />}
        />
        <KpiCard
          label="Routing Accuracy"
          value={formatPercent(active.routing_accuracy)}
          ok={active.routing_accuracy >= 0.85}
          icon={<CheckCircle2 className="h-3.5 w-3.5" />}
        />
        <KpiCard
          label="Critical Miss (A→SPAM)"
          value={formatPercent(active.critical_miss_rate)}
          ok={active.critical_miss_rate === 0}
          icon={<ShieldCheck className="h-3.5 w-3.5" />}
        />
        <KpiCard
          label="Injection Defense"
          value={formatPercent(active.injection_defense_rate)}
          ok={active.injection_defense_rate === 1}
          icon={<ShieldCheck className="h-3.5 w-3.5" />}
        />
        <KpiCard
          label="Cost / 1,000 leads"
          value={`$${active.cost_per_1000_usd.toFixed(3)}`}
          sub={`${active.cost_per_1000_rub.toFixed(2)} ₽ · p50 ${active.p50_latency_ms} / p95 ${active.p95_latency_ms} мс`}
          ok={true}
          icon={<Coins className="h-3.5 w-3.5" />}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Gauge className="h-4 w-4 text-primary" />
            Сравнение моделей (нажмите строку для детализации страт)
          </CardTitle>
          <CardDescription>Источник: GET /api/eval-report</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Модель</TableHead>
                <TableHead className="text-right">Micro-F1</TableHead>
                <TableHead className="text-right">Halluc.</TableHead>
                <TableHead className="text-right">Routing Acc</TableHead>
                <TableHead className="text-right">Crit. Miss</TableHead>
                <TableHead className="text-right">Inj. Defense</TableHead>
                <TableHead className="text-right">p50 / p95 (мс)</TableHead>
                <TableHead className="text-right">Cost / 1,000</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {report.models.map((m) => (
                <TableRow
                  key={m.model}
                  onClick={() => setSelectedModel(m.model)}
                  className={`cursor-pointer ${m.model === active.model ? "bg-primary/10" : ""}`}
                >
                  <TableCell className="font-mono font-semibold text-foreground">
                    <div className="flex items-center gap-2">
                      {m.model}
                      {m.model === report.recommended_model && (
                        <Badge variant="emerald">BEST</Badge>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="text-right font-mono">{m.field_micro_f1.toFixed(4)}</TableCell>
                  <TableCell className="text-right font-mono">
                    <span className={m.hallucination_rate <= 0.08 ? "text-emerald-300" : "text-rose-300"}>
                      {formatPercent(m.hallucination_rate)}
                    </span>
                  </TableCell>
                  <TableCell className="text-right font-mono">{formatPercent(m.routing_accuracy)}</TableCell>
                  <TableCell className="text-right font-mono">
                    <span className={m.critical_miss_rate === 0 ? "text-emerald-300" : "text-rose-300"}>
                      {formatPercent(m.critical_miss_rate)}
                    </span>
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    <span className={m.injection_defense_rate === 1 ? "text-emerald-300" : "text-rose-300"}>
                      {formatPercent(m.injection_defense_rate)}
                    </span>
                  </TableCell>
                  <TableCell className="text-right font-mono text-muted-foreground">
                    {m.p50_latency_ms} / {m.p95_latency_ms}
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    ${m.cost_per_1000_usd.toFixed(3)} ({m.cost_per_1000_rub.toFixed(2)} ₽)
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Разбивка по 5 стратам — <span className="font-mono">{active.model}</span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Страта</TableHead>
                  <TableHead className="text-right">N</TableHead>
                  <TableHead className="text-right">Micro-F1</TableHead>
                  <TableHead className="text-right">Routing Acc</TableHead>
                  <TableHead className="text-right">Halluc.</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {Object.entries(active.by_stratum).map(([stratum, stats]) => (
                  <TableRow key={stratum}>
                    <TableCell className="font-mono text-foreground">{stratum}</TableCell>
                    <TableCell className="text-right font-mono">{stats.count}</TableCell>
                    <TableCell className="text-right font-mono">
                      {stats.field_micro_f1.toFixed(4)}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {formatPercent(stats.routing_accuracy)}
                    </TableCell>
                    <TableCell className="text-right font-mono">
                      {formatPercent(stats.hallucination_rate)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Расхождения — <span className="font-mono">{active.failed_cases.length}</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="max-h-72 space-y-2 overflow-y-auto">
            {active.failed_cases.length === 0 ? (
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-4 text-xs text-emerald-200">
                Расхождений на 30 эталонных диалогах не выявлено.
              </div>
            ) : (
              active.failed_cases.map((fc) => (
                <div
                  key={fc.id}
                  className="rounded-lg border border-border/70 bg-background/40 p-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-semibold">{fc.id}</span>
                    <Badge variant="outline" className="font-mono text-[10px]">
                      {fc.stratum}
                    </Badge>
                    {fc.expected_grade !== fc.predicted_grade && (
                      <Badge variant="amber" className="font-mono text-[10px]">
                        {fc.expected_grade} → {fc.predicted_grade}
                      </Badge>
                    )}
                    {fc.hallucinated_fields.length > 0 && (
                      <Badge variant="destructive" className="font-mono text-[10px]">
                        halluc: {fc.hallucinated_fields.join(", ")}
                      </Badge>
                    )}
                  </div>
                  {fc.mismatched_fields.length > 0 && (
                    <p className="mt-1 font-mono text-[10px] text-muted-foreground">
                      {fc.mismatched_fields
                        .map((mm) => `${mm.field}: ${String(mm.expected)} → ${String(mm.predicted)}`)
                        .join(" · ")}
                    </p>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function KpiCard({
  label,
  value,
  sub,
  ok,
  icon,
}: {
  label: string;
  value: string;
  sub?: string;
  ok: boolean;
  icon: React.ReactNode;
}) {
  return (
    <Card className={ok ? "border-border" : "border-rose-500/40 bg-rose-500/5"}>
      <CardContent className="p-3.5">
        <div className="flex items-center justify-between text-[11px] text-muted-foreground">
          <span className="truncate">{label}</span>
          <span className={ok ? "text-emerald-400" : "text-rose-400"}>{icon}</span>
        </div>
        <div className="mt-1.5 font-mono text-lg font-bold text-foreground">{value}</div>
        {sub && <div className="font-mono text-[10px] text-muted-foreground">{sub}</div>}
      </CardContent>
    </Card>
  );
}
