-- ============================================================================
-- AI Ops Control Center — PostgreSQL Initialization Script
-- Schemas:
--   n8n — workflow engine persistence
--   ops — leads, agent_traces, audit_logs
-- UTF-8 safe for Cyrillic payloads.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS n8n;
CREATE SCHEMA IF NOT EXISTS ops;

-- ----------------------------------------------------------------------------
-- Trigger helper to keep updated_at fresh
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ops.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ----------------------------------------------------------------------------
-- ops.leads — Canonical CRM leads (idempotent upsert by external_chat_id)
-- Note: SPAM is NOT persisted here; it goes strictly to ops.audit_logs.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops.leads (
    id SERIAL PRIMARY KEY,
    external_chat_id TEXT UNIQUE NOT NULL,
    lead_grade TEXT NOT NULL CHECK (lead_grade IN ('A', 'B', 'C', 'ESCALATE')),
    service_category TEXT,
    area_sqm DOUBLE PRECISION,
    budget_rub INTEGER,
    deadline_days INTEGER,
    phone TEXT,
    contact_name TEXT,
    preferred_contact_time TEXT,
    needs_human BOOLEAN NOT NULL DEFAULT FALSE,
    detected_prompt_injection BOOLEAN NOT NULL DEFAULT FALSE,
    confidence DOUBLE PRECISION,
    crm_summary TEXT,
    missing_critical_fields JSONB NOT NULL DEFAULT '[]'::jsonb,
    evidence_quotes JSONB NOT NULL DEFAULT '[]'::jsonb,
    update_count INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ops_leads_grade ON ops.leads (lead_grade);
CREATE INDEX IF NOT EXISTS idx_ops_leads_updated_at ON ops.leads (updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_ops_leads_phone ON ops.leads (phone);

DROP TRIGGER IF EXISTS trg_ops_leads_updated_at ON ops.leads;
CREATE TRIGGER trg_ops_leads_updated_at
    BEFORE UPDATE ON ops.leads
    FOR EACH ROW
    EXECUTE FUNCTION ops.set_updated_at();

-- ----------------------------------------------------------------------------
-- ops.agent_traces — Full step-by-step sub-agent & MCP execution traces
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops.agent_traces (
    id SERIAL PRIMARY KEY,
    trace_id TEXT UNIQUE NOT NULL,
    chat_id TEXT NOT NULL,
    provider TEXT,
    model TEXT,
    lead_grade TEXT,
    steps_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    guardrail_triggered BOOLEAN NOT NULL DEFAULT FALSE,
    used_fallback BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ops_traces_chat_id ON ops.agent_traces (chat_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ops_traces_created_at ON ops.agent_traces (created_at DESC);

-- ----------------------------------------------------------------------------
-- ops.audit_logs — Security events, spam blocks, injections & escalations
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops.audit_logs (
    id SERIAL PRIMARY KEY,
    chat_id TEXT,
    event_type TEXT,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ops_audit_chat_id ON ops.audit_logs (chat_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ops_audit_event_type ON ops.audit_logs (event_type, created_at DESC);
