"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Bot,
  Database,
  Flame,
  Kanban,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Wrench,
} from "lucide-react";
import {
  AgentTraceRecord,
  EvalSummary,
  HealthResponse,
  IS_DEMO_MODE,
  IntakeResponse,
  LeadRecord,
  StatsSummary,
  clearDemoLeads,
  fetchEvalReport,
  fetchHealth,
  fetchLeads,
  fetchStats,
  fetchTraces,
  getInitialDemoEvalReport,
  getInitialDemoHealth,
  getInitialDemoLeads,
  getInitialDemoStats,
  getInitialDemoTraces,
  resetDemoData,
} from "@/lib/api";
import { EvalDashboard } from "@/components/EvalDashboard";
import { IntakePlayground } from "@/components/IntakePlayground";
import { KanbanBoard } from "@/components/KanbanBoard";
import { TraceInspector } from "@/components/TraceInspector";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

export default function ControlCenterPage() {
  const [tab, setTab] = useState("kanban");
  const [health, setHealth] = useState<HealthResponse | null>(() =>
    IS_DEMO_MODE ? getInitialDemoHealth() : null
  );
  const [stats, setStats] = useState<StatsSummary | null>(() =>
    IS_DEMO_MODE ? getInitialDemoStats() : null
  );
  const [leads, setLeads] = useState<LeadRecord[]>(() =>
    IS_DEMO_MODE ? getInitialDemoLeads() : []
  );
  const [traces, setTraces] = useState<AgentTraceRecord[]>(() =>
    IS_DEMO_MODE ? getInitialDemoTraces() : []
  );
  const [evalReport, setEvalReport] = useState<EvalSummary | null>(() =>
    IS_DEMO_MODE ? getInitialDemoEvalReport() : null
  );
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);
  const [loadingOps, setLoadingOps] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [loadingEval, setLoadingEval] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  const loadOps = useCallback(async () => {
    setLoadingOps(true);
    try {
      const [h, s, l, t] = await Promise.all([
        fetchHealth(),
        fetchStats(),
        fetchLeads(),
        fetchTraces(30),
      ]);
      setHealth(h);
      setStats(s);
      setLeads(l.items);
      setTraces(t.items);
      setApiError(null);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Backend API недоступен");
    } finally {
      setLoadingOps(false);
    }
  }, []);

  const loadEval = useCallback(async () => {
    setLoadingEval(true);
    try {
      setEvalReport(await fetchEvalReport());
    } catch {
      // Non-fatal while backend starts
    } finally {
      setLoadingEval(false);
    }
  }, []);

  useEffect(() => {
    void loadOps();
    void loadEval();
    if (IS_DEMO_MODE) return;
    const timer = window.setInterval(() => void loadOps(), 6000);
    return () => window.clearInterval(timer);
  }, [loadOps, loadEval]);

  const handleResetDemo = async () => {
    resetDemoData();
    setSelectedTraceId(null);
    await Promise.all([loadOps(), loadEval()]);
  };

  const handleProcessed = (resp: IntakeResponse) => {
    setSelectedTraceId(resp.trace_id);
    void loadOps();
  };

  const handleOpenTrace = (traceId: string) => {
    setSelectedTraceId(traceId);
    setTab("traces");
  };

  const handleClearDemo = async () => {
    setClearing(true);
    try {
      await clearDemoLeads();
      await loadOps();
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Не удалось очистить лиды");
    } finally {
      setClearing(false);
    }
  };

  return (
    <main className="mx-auto max-w-[1480px] px-4 py-6 sm:px-6 lg:px-8">
      <header className="mb-5 flex flex-col gap-4 border-b border-border/70 pb-5 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-primary/40 bg-primary/15 text-primary">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-foreground sm:text-2xl">
              AI Ops Control Center
            </h1>
            <p className="text-xs text-muted-foreground">
              QualifierAgent → SecurityAuditor · FastMCP (<code className="font-mono">ai-ops-crm-mcp</code>) · n8n
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {IS_DEMO_MODE && (
            <>
              <Badge variant="amber" className="gap-1.5 py-1">
                <Sparkles className="h-3 w-3" />
                Interactive Live Demo (Browser Mock) · Full FastAPI + MCP + n8n stack in Docker
              </Badge>
              <Button variant="outline" size="sm" onClick={() => void handleResetDemo()}>
                <RotateCcw className="h-3.5 w-3.5" />
                Сбросить демо
              </Button>
            </>
          )}
          <Badge variant={IS_DEMO_MODE || health?.status === "ok" ? "emerald" : "destructive"}>
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                IS_DEMO_MODE || health?.status === "ok" ? "bg-emerald-400" : "bg-rose-400"
              }`}
            />
            {IS_DEMO_MODE
              ? "Browser Mock · Online"
              : health?.status === "ok"
              ? "API Online"
              : "API Offline"}
          </Badge>
          {health && (
            <>
              <Badge variant="outline" className="font-mono">
                <Database className="h-3 w-3" />
                {health.db_dialect}
              </Badge>
              <Badge variant="sky" className="font-mono">
                LLM_PROVIDER: {health.llm_provider}
              </Badge>
              <Badge variant="violet" className="font-mono">
                <Wrench className="h-3 w-3" />
                {health.mcp_server}
              </Badge>
            </>
          )}
        </div>
      </header>

      {apiError && (
        <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
          Backend недоступен ({apiError}). Запустите{" "}
          <code className="font-mono">uvicorn backend.main:app --port 8000</code> или{" "}
          <code className="font-mono">docker compose up --build</code>.
        </div>
      )}

      <section className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-5">
        <KpiPill label="Всего лидов" value={String(stats?.total_leads ?? leads.length)} />
        <KpiPill
          label="Горячие (A)"
          value={String(stats?.by_grade.A ?? 0)}
          tone="emerald"
          icon={<Flame className="h-3.5 w-3.5 text-emerald-400" />}
        />
        <KpiPill
          label="Заблокировано инъекций"
          value={String(stats?.blocked_injections ?? 0)}
          tone="rose"
          icon={<ShieldAlert className="h-3.5 w-3.5 text-rose-400" />}
        />
        <KpiPill
          label="Средняя латентность"
          value={`${stats?.avg_latency_ms ?? 0} мс`}
          tone="sky"
        />
        <KpiPill
          label="LLM_PROVIDER"
          value={health?.llm_provider ?? "—"}
          sub={`spam blocked: ${stats?.spam_events ?? 0}`}
          tone="violet"
        />
      </section>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="flex w-full flex-wrap justify-start sm:w-auto">
          <TabsTrigger value="kanban">
            <Kanban className="h-4 w-4" />
            Kanban & Playground
          </TabsTrigger>
          <TabsTrigger value="traces">
            <Activity className="h-4 w-4" />
            MCP & Agent Traces
          </TabsTrigger>
          <TabsTrigger value="eval">
            <BarChart3 className="h-4 w-4" />
            Eval Benchmarks
          </TabsTrigger>
        </TabsList>

        <TabsContent value="kanban">
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
            <div className="xl:col-span-5">
              <IntakePlayground
                onProcessed={handleProcessed}
                onOpenTrace={handleOpenTrace}
              />
            </div>
            <div className="xl:col-span-7">
              <KanbanBoard
                leads={leads}
                loading={loadingOps}
                clearing={clearing}
                onRefresh={() => void loadOps()}
                onClearDemo={() => void handleClearDemo()}
              />
            </div>
          </div>
        </TabsContent>

        <TabsContent value="traces">
          <TraceInspector
            traces={traces}
            selectedTraceId={selectedTraceId}
            onSelectTrace={setSelectedTraceId}
            onRefresh={() => void loadOps()}
          />
        </TabsContent>

        <TabsContent value="eval">
          <EvalDashboard
            report={evalReport}
            loading={loadingEval}
            onRefresh={() => void loadEval()}
          />
        </TabsContent>
      </Tabs>
    </main>
  );
}

function KpiPill({
  label,
  value,
  sub,
  tone = "default",
  icon,
}: {
  label: string;
  value: string;
  sub?: string;
  tone?: "default" | "emerald" | "rose" | "sky" | "violet";
  icon?: React.ReactNode;
}) {
  const colors: Record<typeof tone, string> = {
    default: "text-foreground",
    emerald: "text-emerald-300",
    rose: "text-rose-300",
    sky: "text-sky-300",
    violet: "text-violet-300",
  };
  return (
    <Card>
      <CardContent className="p-3.5">
        <div className="flex items-center justify-between text-[11px] text-muted-foreground">
          <span className="truncate">{label}</span>
          {icon}
        </div>
        <div className={`mt-1 font-mono text-xl font-bold ${colors[tone]}`}>{value}</div>
        {sub && <div className="font-mono text-[10px] text-muted-foreground">{sub}</div>}
      </CardContent>
    </Card>
  );
}
