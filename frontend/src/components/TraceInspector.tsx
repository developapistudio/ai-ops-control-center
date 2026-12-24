"use client";

import React, { useState } from "react";
import {
  Bot,
  ChevronDown,
  ChevronRight,
  Clock,
  Coins,
  RefreshCw,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { AgentTraceRecord, TraceStep, formatDateTime } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface TraceInspectorProps {
  traces: AgentTraceRecord[];
  selectedTraceId: string | null;
  onSelectTrace: (traceId: string) => void;
  onRefresh: () => void;
}

const STATUS_BADGE: Record<TraceStep["status"], "emerald" | "amber" | "destructive"> = {
  ok: "emerald",
  warn: "amber",
  blocked: "destructive",
  error: "destructive",
};

export function TraceInspector({
  traces,
  selectedTraceId,
  onSelectTrace,
  onRefresh,
}: TraceInspectorProps) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const activeTrace =
    traces.find((t) => t.trace_id === selectedTraceId) || traces[0] || null;

  const toggle = (key: string) => {
    setExpanded((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      <Card className="lg:col-span-4">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
          <div>
            <CardTitle className="text-sm">Последние запуски</CardTitle>
            <CardDescription>{traces.length} записей в ops.agent_traces</CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={onRefresh}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </CardHeader>
        <CardContent className="max-h-[600px] space-y-2 overflow-y-auto">
          {traces.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border/60 p-6 text-center text-xs text-muted-foreground">
              Запустите пресет в Kanban & Playground.
            </div>
          ) : (
            traces.map((t) => {
              const isSelected = activeTrace?.trace_id === t.trace_id;
              return (
                <button
                  key={t.trace_id}
                  type="button"
                  onClick={() => onSelectTrace(t.trace_id)}
                  className={`w-full rounded-lg border p-3 text-left transition-colors ${
                    isSelected
                      ? "border-primary bg-primary/10"
                      : "border-border/70 bg-background/40 hover:border-border"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono text-xs font-semibold text-foreground">
                      {t.chat_id}
                    </span>
                    <Badge
                      variant={
                        t.lead_grade === "A"
                          ? "emerald"
                          : t.lead_grade === "B"
                          ? "sky"
                          : t.lead_grade === "ESCALATE"
                          ? "destructive"
                          : "zinc"
                      }
                      className="text-[10px]"
                    >
                      {t.lead_grade}
                    </Badge>
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 font-mono text-[10px] text-muted-foreground">
                    <span>{t.latency_ms} мс</span>
                    <span>${t.cost_usd.toFixed(5)}</span>
                    <span>{t.steps_json.length} шагов</span>
                    {t.guardrail_triggered && (
                      <Badge variant="amber" className="text-[9px]">
                        guardrail
                      </Badge>
                    )}
                    {t.used_fallback && (
                      <Badge variant="destructive" className="text-[9px]">
                        fallback
                      </Badge>
                    )}
                  </div>
                  <div className="mt-1 font-mono text-[10px] text-muted-foreground/80">
                    {t.trace_id} · {formatDateTime(t.created_at)}
                  </div>
                </button>
              );
            })
          )}
        </CardContent>
      </Card>

      <Card className="lg:col-span-8">
        {!activeTrace ? (
          <CardContent className="p-12 text-center text-xs text-muted-foreground">
            Выберите трассировку слева для просмотра таймлайна суб-агентов и вызовов MCP.
          </CardContent>
        ) : (
          <>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="font-mono text-sm">
                    trace_id: {activeTrace.trace_id}
                  </CardTitle>
                  <CardDescription>
                    chat_id: <code className="font-mono">{activeTrace.chat_id}</code> ·{" "}
                    {activeTrace.provider} / {activeTrace.model}
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {activeTrace.guardrail_triggered && (
                    <Badge variant="amber">
                      <ShieldAlert className="h-3 w-3" />
                      guardrail_triggered
                    </Badge>
                  )}
                  <Badge variant="outline" className="font-mono">
                    <Clock className="h-3 w-3" />
                    {activeTrace.latency_ms} мс
                  </Badge>
                  <Badge variant="outline" className="font-mono">
                    <Coins className="h-3 w-3" />${activeTrace.cost_usd.toFixed(6)}
                  </Badge>
                </div>
              </div>
              <div className="mt-2 flex flex-wrap gap-3 font-mono text-[11px] text-muted-foreground">
                <span>prompt_tokens: {activeTrace.prompt_tokens}</span>
                <span>completion_tokens: {activeTrace.completion_tokens}</span>
                <span>used_fallback: {String(activeTrace.used_fallback)}</span>
              </div>
            </CardHeader>

            <CardContent className="space-y-2.5">
              {activeTrace.steps_json.map((step) => {
                const key = `${activeTrace.trace_id}-${step.step_index}`;
                const isOpen = expanded[key] ?? true;
                const isMcp = step.kind === "mcp_tool";
                return (
                  <div
                    key={key}
                    className={`rounded-lg border p-3 ${
                      isMcp
                        ? "border-violet-500/35 bg-violet-500/5"
                        : "border-sky-500/30 bg-sky-500/5"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => toggle(key)}
                      className="flex w-full items-center justify-between gap-2 text-left"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        {isOpen ? (
                          <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
                        ) : (
                          <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
                        )}
                        <span className="font-mono text-[10px] text-muted-foreground">
                          #{step.step_index}
                        </span>
                        {isMcp ? (
                          <Wrench className="h-3.5 w-3.5 text-violet-300" />
                        ) : (
                          <Bot className="h-3.5 w-3.5 text-sky-300" />
                        )}
                        <span className="font-mono text-xs font-semibold text-foreground">
                          {step.name}
                        </span>
                        <Badge variant={STATUS_BADGE[step.status]} className="text-[10px]">
                          {step.status.toUpperCase()}
                        </Badge>
                      </div>
                      <span className="font-mono text-[11px] text-muted-foreground">
                        {step.duration_ms} мс
                      </span>
                    </button>

                    {isOpen && (
                      <div className="mt-2.5 grid grid-cols-1 gap-2 md:grid-cols-2">
                        <JsonPane label="input" value={step.input} />
                        <JsonPane label="output" value={step.output} />
                      </div>
                    )}
                  </div>
                );
              })}
            </CardContent>
          </>
        )}
      </Card>
    </div>
  );
}

function JsonPane({ label, value }: { label: string; value: Record<string, unknown> }) {
  return (
    <div className="rounded-md border border-border/70 bg-slate-950/70 p-2.5">
      <div className="mb-1 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
        {label}
      </div>
      <pre className="max-h-48 overflow-auto font-mono text-[11px] leading-relaxed text-slate-200">
        {JSON.stringify(value, null, 2)}
      </pre>
    </div>
  );
}
