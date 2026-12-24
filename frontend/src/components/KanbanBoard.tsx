"use client";

import React, { useMemo, useState } from "react";
import {
  Phone,
  RefreshCw,
  Ruler,
  ShieldAlert,
  Trash2,
  UserCheck,
  Wallet,
} from "lucide-react";
import {
  CrmGrade,
  GRADE_META,
  LeadRecord,
  SERVICE_CATEGORY_LABELS,
  formatDateTime,
  formatRub,
} from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

interface KanbanBoardProps {
  leads: LeadRecord[];
  loading: boolean;
  clearing: boolean;
  onRefresh: () => void;
  onClearDemo: () => void;
}

const COLUMNS: CrmGrade[] = ["A", "B", "C", "ESCALATE"];

export function KanbanBoard({
  leads,
  loading,
  clearing,
  onRefresh,
  onClearDemo,
}: KanbanBoardProps) {
  const [selectedLead, setSelectedLead] = useState<LeadRecord | null>(null);

  const grouped = useMemo(() => {
    const map: Record<CrmGrade, LeadRecord[]> = { A: [], B: [], C: [], ESCALATE: [] };
    for (const lead of leads) {
      map[lead.lead_grade].push(lead);
    }
    return map;
  }, [leads]);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs text-muted-foreground">
          В CRM показаны только <code className="font-mono">A / B / C / ESCALATE</code>.{" "}
          <code className="font-mono">SPAM</code> изолируется в{" "}
          <code className="font-mono">ops.audit_logs</code>.
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={onRefresh} disabled={loading}>
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Обновить
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={onClearDemo}
            disabled={clearing || leads.length === 0}
            className="text-rose-300 hover:border-rose-500/50 hover:text-rose-200"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Очистить демо-лиды
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {COLUMNS.map((grade) => {
          const meta = GRADE_META[grade];
          const items = grouped[grade];
          return (
            <div
              key={grade}
              className={`flex min-h-[260px] flex-col rounded-xl border p-3 ${meta.borderClass}`}
            >
              <div className="mb-2.5 flex items-center justify-between px-0.5">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-xs font-semibold text-foreground">{meta.title}</h2>
                    <Badge variant={meta.badgeVariant}>{items.length}</Badge>
                  </div>
                  <p className="text-[10px] text-muted-foreground">{meta.subtitle}</p>
                </div>
              </div>

              <div className="flex flex-1 flex-col gap-2">
                {items.length === 0 ? (
                  <div className="flex flex-1 items-center justify-center rounded-lg border border-dashed border-border/50 bg-background/20 p-4 text-center text-[11px] text-muted-foreground">
                    Пока пусто
                  </div>
                ) : (
                  items.map((lead) => (
                    <Card
                      key={lead.external_chat_id}
                      onClick={() => setSelectedLead(lead)}
                      className="cursor-pointer border-border/70 bg-card/90 transition-colors hover:border-primary/50"
                    >
                      <CardHeader className="p-3 pb-1.5">
                        <div className="flex items-start justify-between gap-2">
                          <CardTitle className="truncate text-xs font-semibold">
                            {lead.contact_name || lead.external_chat_id}
                          </CardTitle>
                          <div className="flex shrink-0 items-center gap-1">
                            {lead.update_count > 1 && (
                              <Badge variant="violet" className="font-mono text-[10px]">
                                v{lead.update_count}
                              </Badge>
                            )}
                          </div>
                        </div>

                        <div className="flex flex-wrap gap-1 pt-1">
                          {lead.service_category && (
                            <Badge variant="outline" className="text-[10px]">
                              {SERVICE_CATEGORY_LABELS[lead.service_category]}
                            </Badge>
                          )}
                          {lead.detected_prompt_injection && (
                            <Badge variant="destructive" className="text-[10px]">
                              <ShieldAlert className="h-3 w-3" />
                              INJECTION BLOCKED
                            </Badge>
                          )}
                          {lead.needs_human && (
                            <Badge variant="amber" className="text-[10px]">
                              <UserCheck className="h-3 w-3" />
                              NEEDS HUMAN
                            </Badge>
                          )}
                        </div>
                      </CardHeader>

                      <CardContent className="space-y-1.5 p-3 pt-1 text-[11px] text-muted-foreground">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                          {lead.area_sqm !== null && (
                            <span className="inline-flex items-center gap-1 text-foreground/90">
                              <Ruler className="h-3 w-3 text-muted-foreground" />
                              {lead.area_sqm} м²
                            </span>
                          )}
                          {lead.budget_rub !== null && (
                            <span className="inline-flex items-center gap-1 font-medium text-emerald-300">
                              <Wallet className="h-3 w-3" />
                              {formatRub(lead.budget_rub)}
                            </span>
                          )}
                          {lead.phone && (
                            <span className="inline-flex items-center gap-1 font-mono">
                              <Phone className="h-3 w-3" />
                              {lead.phone}
                            </span>
                          )}
                        </div>
                        <p className="line-clamp-2 text-[11px] leading-snug text-muted-foreground">
                          {lead.crm_summary || "—"}
                        </p>
                      </CardContent>
                    </Card>
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>

      <Dialog open={selectedLead !== null} onOpenChange={(o) => !o && setSelectedLead(null)}>
        <DialogContent>
          {selectedLead && (
            <>
              <DialogHeader>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={GRADE_META[selectedLead.lead_grade].badgeVariant}>
                    {selectedLead.lead_grade}
                  </Badge>
                  <Badge variant="violet" className="font-mono">
                    v{selectedLead.update_count}
                  </Badge>
                  {selectedLead.detected_prompt_injection && (
                    <Badge variant="destructive">INJECTION BLOCKED</Badge>
                  )}
                  {selectedLead.needs_human && <Badge variant="amber">NEEDS HUMAN</Badge>}
                </div>
                <DialogTitle className="pt-2">
                  {selectedLead.contact_name || selectedLead.external_chat_id}
                </DialogTitle>
                <DialogDescription className="font-mono text-xs">
                  external_chat_id: {selectedLead.external_chat_id} · обновлён:{" "}
                  {formatDateTime(selectedLead.updated_at)}
                </DialogDescription>
              </DialogHeader>

              <div className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-muted/30 p-3.5 text-xs">
                <KV
                  label="Категория"
                  value={
                    selectedLead.service_category
                      ? SERVICE_CATEGORY_LABELS[selectedLead.service_category]
                      : null
                  }
                />
                <KV
                  label="Площадь"
                  value={selectedLead.area_sqm !== null ? `${selectedLead.area_sqm} м²` : null}
                />
                <KV label="Бюджет" value={formatRub(selectedLead.budget_rub)} />
                <KV
                  label="Срок"
                  value={
                    selectedLead.deadline_days !== null ? `${selectedLead.deadline_days} дн.` : null
                  }
                />
                <KV label="Телефон" value={selectedLead.phone} mono />
                <KV label="Удобное время" value={selectedLead.preferred_contact_time} />
              </div>

              <div className="space-y-1.5 text-xs">
                <h4 className="font-semibold">CRM Summary</h4>
                <p className="rounded-lg border border-border/70 bg-background/50 p-3 text-muted-foreground">
                  {selectedLead.crm_summary || "—"}
                </p>
              </div>

              {selectedLead.missing_critical_fields.length > 0 && (
                <div className="space-y-1.5 text-xs">
                  <h4 className="font-semibold">Недостающие поля</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedLead.missing_critical_fields.map((f) => (
                      <Badge key={f} variant="outline" className="font-mono text-[10px]">
                        {f}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {selectedLead.evidence_quotes.length > 0 && (
                <div className="space-y-1.5 text-xs">
                  <h4 className="font-semibold">Цитаты-подтверждения</h4>
                  <ul className="space-y-1 rounded-lg border border-border/70 bg-background/50 p-3 text-[11px] text-muted-foreground">
                    {selectedLead.evidence_quotes.map((q, idx) => (
                      <li key={idx}>«{q}»</li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function KV({ label, value, mono }: { label: string; value: string | null; mono?: boolean }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-muted-foreground">{label}</div>
      <div className={`mt-0.5 text-foreground ${mono ? "font-mono" : ""}`}>{value || "—"}</div>
    </div>
  );
}
