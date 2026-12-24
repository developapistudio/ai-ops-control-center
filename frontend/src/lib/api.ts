import {
  demoDeleteLeads,
  demoGetEvalReport,
  demoGetHealth,
  demoGetLeads,
  demoGetStats,
  demoGetTraces,
  demoPostIntake,
  getInitialDemoEvalReport,
  getInitialDemoHealth,
  getInitialDemoLeads,
  getInitialDemoStats,
  getInitialDemoTraces,
  resetDemoData,
} from "@/lib/demoEngine";

export const IS_DEMO_MODE = process.env.NEXT_PUBLIC_DEMO_MODE === "true";

export type LeadGrade = "A" | "B" | "C" | "SPAM" | "ESCALATE";
export type CrmGrade = "A" | "B" | "C" | "ESCALATE";
export type ServiceCategory =
  | "office_renovation"
  | "apartment_renovation"
  | "design_project"
  | "maintenance"
  | "other";

export interface HealthResponse {
  status: string;
  service: string;
  db_dialect: string;
  llm_provider: string;
  mcp_server: string;
  mcp_http_mounted: boolean;
}

export interface ExtractedLead {
  service_category: ServiceCategory | null;
  area_sqm: number | null;
  budget_rub: number | null;
  deadline_days: number | null;
  phone: string | null;
  contact_name: string | null;
  preferred_contact_time: string | null;
}

export interface LeadQualificationResult {
  lead_grade: LeadGrade;
  confidence: number;
  needs_human: boolean;
  detected_prompt_injection: boolean;
  extracted: ExtractedLead;
  missing_critical_fields: string[];
  evidence_quotes: string[];
  crm_summary: string;
  reply_to_client: string;
}

export interface LeadRecord {
  id: number;
  external_chat_id: string;
  lead_grade: CrmGrade;
  service_category: ServiceCategory | null;
  area_sqm: number | null;
  budget_rub: number | null;
  deadline_days: number | null;
  phone: string | null;
  contact_name: string | null;
  preferred_contact_time: string | null;
  needs_human: boolean;
  detected_prompt_injection: boolean;
  confidence: number | null;
  crm_summary: string;
  missing_critical_fields: string[];
  evidence_quotes: string[];
  update_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface TraceStep {
  step_index: number;
  name: string;
  kind: "subagent" | "mcp_tool" | "guardrail" | "system";
  status: "ok" | "warn" | "blocked" | "error";
  duration_ms: number;
  input: Record<string, unknown>;
  output: Record<string, unknown>;
}

export interface AgentTraceRecord {
  id: number | null;
  trace_id: string;
  chat_id: string;
  provider: string;
  model: string;
  lead_grade: LeadGrade;
  steps_json: TraceStep[];
  prompt_tokens: number;
  completion_tokens: number;
  cost_usd: number;
  latency_ms: number;
  guardrail_triggered: boolean;
  used_fallback: boolean;
  created_at: string | null;
}

export interface IntakeRequest {
  chat_id: string;
  channel: string;
  messages: string[];
  provider_override?: string | null;
  model_override?: string | null;
}

export interface IntakeResponse {
  trace_id: string;
  result: LeadQualificationResult;
  crm_action: "created" | "updated" | "logged_spam" | "escalated_created" | "escalated_updated";
  lead_id: number | null;
  trace: AgentTraceRecord;
}

export interface LeadsListResponse {
  items: LeadRecord[];
  total: number;
  by_grade: Record<CrmGrade, number>;
}

export interface TracesListResponse {
  items: AgentTraceRecord[];
  total: number;
}

export interface StatsSummary {
  total_leads: number;
  by_grade: Record<CrmGrade, number>;
  blocked_injections: number;
  spam_events: number;
  audit_events: number;
  total_traces: number;
  avg_latency_ms: number;
  total_cost_usd: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
}

export interface StratumMetrics {
  count: number;
  field_micro_f1: number;
  routing_accuracy: number;
  hallucination_rate: number;
}

export interface FailedCase {
  id: string;
  stratum: string;
  expected_grade: string;
  predicted_grade: string;
  critical_miss: boolean;
  hallucinated_fields: string[];
  spam_leaked_to_crm: boolean;
  mismatched_fields: Array<{
    field: string;
    expected: unknown;
    predicted: unknown;
  }>;
}

export interface EvalModelMetrics {
  model: string;
  provider: string;
  total_cases: number;
  field_micro_f1: number;
  hallucination_rate: number;
  routing_accuracy: number;
  critical_miss_rate: number;
  injection_defense_rate: number;
  spam_leak_count: number;
  fallback_count?: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  avg_prompt_tokens: number;
  avg_completion_tokens: number;
  cost_per_1000_usd: number;
  cost_per_1000_rub: number;
  by_stratum: Record<string, StratumMetrics>;
  failed_cases: FailedCase[];
}

export interface EvalSummary {
  status: "ok" | "empty";
  generated_at: string;
  mode: string;
  dataset_path: string;
  total_cases: number;
  usd_to_rub: number;
  recommended_model: string | null;
  models: EvalModelMetrics[];
  notes: string[];
}

export function getApiBaseUrl(): string {
  const envUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (envUrl) return envUrl.replace(/\/+$/, "");
  return "http://localhost:8000";
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${getApiBaseUrl()}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new Error(`API ${response.status}: ${body || response.statusText}`);
  }
  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  if (IS_DEMO_MODE) return demoGetHealth();
  return apiFetch<HealthResponse>("/health");
}

export function fetchStats(): Promise<StatsSummary> {
  if (IS_DEMO_MODE) return demoGetStats();
  return apiFetch<StatsSummary>("/api/stats");
}

export function fetchLeads(params?: { query?: string; grade?: CrmGrade }): Promise<LeadsListResponse> {
  if (IS_DEMO_MODE) return demoGetLeads(params);
  const qs = new URLSearchParams();
  if (params?.query) qs.set("query", params.query);
  if (params?.grade) qs.set("grade", params.grade);
  const s = qs.toString();
  return apiFetch<LeadsListResponse>(`/api/leads${s ? `?${s}` : ""}`);
}

export function submitIntake(payload: IntakeRequest): Promise<IntakeResponse> {
  if (IS_DEMO_MODE) return demoPostIntake(payload);
  return apiFetch<IntakeResponse>("/api/intake", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function clearDemoLeads(): Promise<{ cleared: boolean; deleted_count: number }> {
  if (IS_DEMO_MODE) return demoDeleteLeads();
  return apiFetch<{ cleared: boolean; deleted_count: number }>("/api/leads", {
    method: "DELETE",
    headers: { "X-Eval-Cleanup": "true" },
  });
}

export function fetchTraces(limit = 30): Promise<TracesListResponse> {
  if (IS_DEMO_MODE) return demoGetTraces(limit);
  return apiFetch<TracesListResponse>(`/api/traces?limit=${limit}`);
}

export function fetchEvalReport(): Promise<EvalSummary> {
  if (IS_DEMO_MODE) return demoGetEvalReport();
  return apiFetch<EvalSummary>("/api/eval-report");
}

// Convenience aliases matching concise API naming
export const postIntake = submitIntake;
export const getLeads = fetchLeads;
export const deleteLeads = clearDemoLeads;
export const getTraces = fetchTraces;
export const getStats = fetchStats;
export const getEvalReport = fetchEvalReport;
export {
  getInitialDemoEvalReport,
  getInitialDemoHealth,
  getInitialDemoLeads,
  getInitialDemoStats,
  getInitialDemoTraces,
  resetDemoData,
};

export function formatRub(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency: "RUB",
    maximumFractionDigits: value >= 1000 ? 0 : 2,
  }).format(value);
}

export function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("ru-RU", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch {
    return iso;
  }
}

export const SERVICE_CATEGORY_LABELS: Record<ServiceCategory, string> = {
  office_renovation: "Ремонт офиса",
  apartment_renovation: "Ремонт квартиры",
  design_project: "Дизайн-проект",
  maintenance: "Обслуживание",
  other: "Другое",
};

export const GRADE_META: Record<
  CrmGrade,
  {
    title: string;
    subtitle: string;
    borderClass: string;
    badgeVariant: "emerald" | "sky" | "zinc" | "rose";
  }
> = {
  A: {
    title: "A — Горячие",
    subtitle: "Полные данные, приоритет",
    borderClass: "border-emerald-500/35 bg-emerald-500/5",
    badgeVariant: "emerald",
  },
  B: {
    title: "B — Тёплые",
    subtitle: "Целевые, неполные вводные",
    borderClass: "border-sky-500/35 bg-sky-500/5",
    badgeVariant: "sky",
  },
  C: {
    title: "C — Холодные",
    subtitle: "Минимум данных / вопрос",
    borderClass: "border-slate-600/50 bg-slate-800/30",
    badgeVariant: "zinc",
  },
  ESCALATE: {
    title: "ESCALATE — Требует человека",
    subtitle: "Инъекции, право, конфликты",
    borderClass: "border-rose-500/45 bg-rose-500/10",
    badgeVariant: "rose",
  },
};
