-- Generated from AI_service Alembic revision 0019. Do not edit by hand.
-- For an EMPTY AI database only; existing installations must use alembic upgrade head.
-- Requires PostgreSQL with pgvector. Never execute against the ERP database.
BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE ai_jobs (
    id UUID NOT NULL, 
    job_type VARCHAR(50) NOT NULL, 
    scope JSONB NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    progress INTEGER NOT NULL, 
    result_summary JSONB NOT NULL, 
    errors JSONB NOT NULL, 
    trace_id VARCHAR(64) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    started_at TIMESTAMP WITH TIME ZONE, 
    finished_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_ai_jobs_job_type ON ai_jobs (job_type);

CREATE INDEX ix_ai_jobs_status ON ai_jobs (status);

CREATE INDEX ix_ai_jobs_trace_id ON ai_jobs (trace_id);

CREATE TABLE chat_sessions (
    id VARCHAR(100) NOT NULL, 
    user_id VARCHAR(100), 
    status VARCHAR(20) NOT NULL, 
    company_context JSONB NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_chat_sessions_status ON chat_sessions (status);

CREATE INDEX ix_chat_sessions_user_id ON chat_sessions (user_id);

CREATE TABLE forecasts (
    id UUID NOT NULL, 
    product_id BIGINT NOT NULL, 
    run_date DATE NOT NULL, 
    data_profile VARCHAR(20) NOT NULL, 
    method VARCHAR(30) NOT NULL, 
    horizon_days INTEGER NOT NULL, 
    forecast_qty FLOAT NOT NULL, 
    lower_bound FLOAT NOT NULL, 
    upper_bound FLOAT NOT NULL, 
    mape FLOAT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_forecasts_product_id ON forecasts (product_id);

CREATE INDEX ix_forecasts_run_date ON forecasts (run_date);

CREATE TABLE legal_documents (
    id UUID NOT NULL, 
    document_number VARCHAR(100) NOT NULL, 
    title TEXT NOT NULL, 
    document_type VARCHAR(50) NOT NULL, 
    issuer VARCHAR(255), 
    issued_date DATE, 
    effective_from DATE, 
    effective_to DATE, 
    status VARCHAR(20) NOT NULL, 
    source_type VARCHAR(30) NOT NULL, 
    minio_key VARCHAR(512) NOT NULL, 
    tax_types VARCHAR[] NOT NULL, 
    chunk_count INTEGER NOT NULL, 
    error TEXT, 
    uploaded_by VARCHAR(100), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_legal_documents_document_number ON legal_documents (document_number);

CREATE INDEX ix_legal_documents_status ON legal_documents (status);

CREATE TABLE pricing_suggestions (
    id UUID NOT NULL, 
    product_id BIGINT NOT NULL, 
    run_date DATE NOT NULL, 
    reason_code VARCHAR(50) NOT NULL, 
    days_of_inventory FLOAT, 
    suggested_action VARCHAR(100) NOT NULL, 
    suggested_price FLOAT, 
    explanation TEXT, 
    status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_pricing_suggestions_product_id ON pricing_suggestions (product_id);

CREATE INDEX ix_pricing_suggestions_run_date ON pricing_suggestions (run_date);

CREATE TABLE restock_suggestions (
    id UUID NOT NULL, 
    product_id BIGINT NOT NULL, 
    run_date DATE NOT NULL, 
    current_stock FLOAT NOT NULL, 
    reorder_point FLOAT NOT NULL, 
    suggested_qty FLOAT NOT NULL, 
    days_until_stockout FLOAT, 
    priority VARCHAR(20) NOT NULL, 
    explanation TEXT, 
    status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_restock_suggestions_product_id ON restock_suggestions (product_id);

CREATE INDEX ix_restock_suggestions_run_date ON restock_suggestions (run_date);

CREATE TABLE ai_traces (
    id UUID NOT NULL, 
    trace_id VARCHAR(64) NOT NULL, 
    flow VARCHAR(30), 
    job_id UUID, 
    session_id VARCHAR(100), 
    node_name VARCHAR(100) NOT NULL, 
    model_name VARCHAR(100), 
    prompt_version VARCHAR(50), 
    input_tokens INTEGER NOT NULL, 
    output_tokens INTEGER NOT NULL, 
    estimated_cost FLOAT NOT NULL, 
    duration_ms INTEGER NOT NULL, 
    used_fallback BOOLEAN NOT NULL, 
    input_excerpt TEXT, 
    output_excerpt TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(job_id) REFERENCES ai_jobs (id) ON DELETE SET NULL
);

CREATE INDEX ix_ai_traces_created_at ON ai_traces (created_at);

CREATE INDEX ix_ai_traces_flow ON ai_traces (flow);

CREATE INDEX ix_ai_traces_session_id ON ai_traces (session_id);

CREATE INDEX ix_ai_traces_trace_id ON ai_traces (trace_id);

CREATE TABLE chat_messages (
    id UUID NOT NULL, 
    session_id VARCHAR(100) NOT NULL, 
    role VARCHAR(20) NOT NULL, 
    content TEXT NOT NULL, 
    intent VARCHAR(50), 
    confidence FLOAT, 
    needs_expert BOOLEAN NOT NULL, 
    clarification TEXT, 
    caveats JSONB NOT NULL, 
    reviewed_by VARCHAR(100), 
    reviewed_at TIMESTAMP WITH TIME ZONE, 
    trace_id VARCHAR(64), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(session_id) REFERENCES chat_sessions (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_messages_session_id ON chat_messages (session_id);

CREATE INDEX ix_chat_messages_trace_id ON chat_messages (trace_id);

CREATE TABLE legal_chunks (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    parent_chunk_id UUID, 
    structure_path VARCHAR(512) NOT NULL, 
    level VARCHAR(20) NOT NULL, 
    order_no INTEGER NOT NULL, 
    content TEXT NOT NULL, 
    token_count INTEGER NOT NULL, 
    tax_types VARCHAR[] NOT NULL, 
    embedding VECTOR(1024), 
    content_tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED, 
    status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(document_id) REFERENCES legal_documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(parent_chunk_id) REFERENCES legal_chunks (id) ON DELETE SET NULL
);

CREATE INDEX ix_legal_chunks_content_tsv_gin ON legal_chunks USING gin (content_tsv);

CREATE INDEX ix_legal_chunks_document_id ON legal_chunks (document_id);

CREATE INDEX ix_legal_chunks_document_status ON legal_chunks (document_id, status);

CREATE INDEX ix_legal_chunks_embedding_hnsw ON legal_chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

CREATE INDEX ix_legal_chunks_status ON legal_chunks (status);

CREATE TABLE legal_document_relations (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    related_document_id UUID NOT NULL, 
    relation_type VARCHAR(20) NOT NULL, 
    note TEXT, 
    PRIMARY KEY (id), 
    FOREIGN KEY(document_id) REFERENCES legal_documents (id) ON DELETE CASCADE, 
    FOREIGN KEY(related_document_id) REFERENCES legal_documents (id) ON DELETE CASCADE
);

CREATE INDEX ix_legal_document_relations_document_id ON legal_document_relations (document_id);

CREATE INDEX ix_legal_document_relations_related_document_id ON legal_document_relations (related_document_id);

CREATE TABLE tax_alerts (
    id UUID NOT NULL, 
    product_id BIGINT NOT NULL, 
    current_tax_category_id BIGINT, 
    suggested_tax_category_id BIGINT, 
    suggested_rate FLOAT, 
    severity VARCHAR(20) NOT NULL, 
    confidence FLOAT NOT NULL, 
    source VARCHAR(20) NOT NULL, 
    legal_basis JSONB NOT NULL, 
    reasoning TEXT, 
    status VARCHAR(20) NOT NULL, 
    job_id UUID, 
    first_detected_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    last_detected_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    resolved_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(job_id) REFERENCES ai_jobs (id) ON DELETE SET NULL
);

CREATE INDEX ix_tax_alerts_product_status ON tax_alerts (product_id, status);

CREATE INDEX ix_tax_alerts_status ON tax_alerts (status);

CREATE TABLE tax_rules (
    id UUID NOT NULL, 
    rule_type VARCHAR(30) NOT NULL, 
    category_pattern VARCHAR(255), 
    product_id BIGINT, 
    tax_category_id BIGINT, 
    allowed_rates FLOAT[], 
    legal_document_id UUID, 
    structure_path VARCHAR(512), 
    priority INTEGER NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    created_by VARCHAR(100), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(legal_document_id) REFERENCES legal_documents (id) ON DELETE SET NULL
);

CREATE INDEX ix_tax_rules_product_id ON tax_rules (product_id);

CREATE INDEX ix_tax_rules_rule_type ON tax_rules (rule_type);

CREATE TABLE alert_feedback (
    id UUID NOT NULL, 
    alert_id UUID NOT NULL, 
    action VARCHAR(20) NOT NULL, 
    chosen_tax_category_id BIGINT, 
    reason TEXT, 
    user_id VARCHAR(100), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(alert_id) REFERENCES tax_alerts (id) ON DELETE CASCADE
);

CREATE INDEX ix_alert_feedback_alert_id ON alert_feedback (alert_id);

CREATE TABLE chat_citations (
    id UUID NOT NULL, 
    message_id UUID NOT NULL, 
    chunk_id UUID, 
    document_number VARCHAR(100), 
    structure_path VARCHAR(512), 
    quote TEXT NOT NULL, 
    label VARCHAR(10), 
    order_no INTEGER NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(chunk_id) REFERENCES legal_chunks (id) ON DELETE SET NULL, 
    FOREIGN KEY(message_id) REFERENCES chat_messages (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_citations_message_id ON chat_citations (message_id);

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0002

ALTER TABLE legal_chunks ADD COLUMN embedding_model VARCHAR(200);

CREATE INDEX ix_legal_chunks_embedding_model ON legal_chunks (embedding_model);

UPDATE legal_chunks SET embedding_model = 'openai/text-embedding-3-large' WHERE embedding IS NOT NULL;

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

-- Running upgrade 0002 -> 0003

ALTER TABLE chat_sessions ALTER COLUMN user_id TYPE BIGINT USING CASE WHEN user_id ~ '^[0-9]{1,18}$' THEN user_id::bigint END;

ALTER TABLE chat_messages ALTER COLUMN reviewed_by TYPE BIGINT USING CASE WHEN reviewed_by ~ '^[0-9]{1,18}$' THEN reviewed_by::bigint END;

ALTER TABLE alert_feedback ALTER COLUMN user_id TYPE BIGINT USING CASE WHEN user_id ~ '^[0-9]{1,18}$' THEN user_id::bigint END;

ALTER TABLE tax_rules ALTER COLUMN created_by TYPE BIGINT USING CASE WHEN created_by ~ '^[0-9]{1,18}$' THEN created_by::bigint END;

ALTER TABLE legal_documents ALTER COLUMN uploaded_by TYPE BIGINT USING CASE WHEN uploaded_by ~ '^[0-9]{1,18}$' THEN uploaded_by::bigint END;

ALTER TABLE chat_sessions ADD COLUMN title VARCHAR(255);

ALTER TABLE chat_messages ADD COLUMN is_correct BOOLEAN;

ALTER TABLE chat_messages ADD COLUMN feedback_note TEXT;

ALTER TABLE tax_rules ADD COLUMN category_id BIGINT;

CREATE INDEX ix_tax_rules_category_id ON tax_rules (category_id);

ALTER TABLE forecasts ADD COLUMN variant_id BIGINT;

CREATE INDEX ix_forecasts_variant_id ON forecasts (variant_id);

ALTER TABLE restock_suggestions ADD COLUMN variant_id BIGINT;

CREATE INDEX ix_restock_suggestions_variant_id ON restock_suggestions (variant_id);

ALTER TABLE pricing_suggestions ADD COLUMN variant_id BIGINT;

CREATE INDEX ix_pricing_suggestions_variant_id ON pricing_suggestions (variant_id);

ALTER TABLE restock_suggestions ADD COLUMN supplier_id BIGINT;

ALTER TABLE restock_suggestions ADD COLUMN purchase_order_id BIGINT;

ALTER TABLE pricing_suggestions ALTER COLUMN suggested_price TYPE NUMERIC(15, 2) USING suggested_price::numeric(15,2);

ALTER TABLE pricing_suggestions ADD COLUMN current_price NUMERIC(15, 2);

ALTER TABLE pricing_suggestions ADD COLUMN applied_by BIGINT;

ALTER TABLE pricing_suggestions ADD COLUMN applied_at TIMESTAMP WITH TIME ZONE;

UPDATE alembic_version SET version_num='0003' WHERE alembic_version.version_num = '0002';

-- Running upgrade 0003 -> 0004

DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM forecasts WHERE variant_id IS NULL) THEN
                RAISE EXCEPTION '0004: fill forecasts.variant_id from verified ERP mappings before upgrading';
            END IF;
        END $$;;

DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM restock_suggestions WHERE variant_id IS NULL) THEN
                RAISE EXCEPTION '0004: fill restock_suggestions.variant_id from verified ERP mappings before upgrading';
            END IF;
        END $$;;

DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pricing_suggestions WHERE variant_id IS NULL) THEN
                RAISE EXCEPTION '0004: fill pricing_suggestions.variant_id from verified ERP mappings before upgrading';
            END IF;
        END $$;;

CREATE TABLE ai_settings (
    key VARCHAR(100) NOT NULL, 
    value JSONB NOT NULL, 
    description TEXT, 
    updated_by BIGINT, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (key)
);

CREATE TABLE legal_document_versions (
    id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    version_no INTEGER NOT NULL, 
    content_hash VARCHAR(64), 
    minio_key VARCHAR(512) NOT NULL, 
    metadata_snapshot JSONB DEFAULT '{}'::jsonb NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_legal_versions_number CHECK (version_no > 0), 
    FOREIGN KEY(document_id) REFERENCES legal_documents (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_legal_versions_number UNIQUE (document_id, version_no)
);

CREATE INDEX ix_legal_document_versions_document_id ON legal_document_versions (document_id);

CREATE TABLE chat_reviews (
    id UUID NOT NULL, 
    message_id UUID NOT NULL, 
    corrected_message_id UUID, 
    reviewer_id BIGINT NOT NULL, 
    decision VARCHAR(20) NOT NULL, 
    reason TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_chat_reviews_reject_reason CHECK (decision <> 'rejected' OR NULLIF(btrim(reason), '') IS NOT NULL), 
    CONSTRAINT ck_chat_reviews_decision CHECK (decision IN ('approved', 'rejected')), 
    FOREIGN KEY(corrected_message_id) REFERENCES chat_messages (id) ON DELETE SET NULL, 
    FOREIGN KEY(message_id) REFERENCES chat_messages (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_reviews_message_id ON chat_reviews (message_id);

CREATE TABLE forecast_points (
    id UUID NOT NULL, 
    forecast_id UUID NOT NULL, 
    forecast_date DATE NOT NULL, 
    predicted_qty FLOAT NOT NULL, 
    lower_bound FLOAT NOT NULL, 
    upper_bound FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_forecast_points_bounds CHECK (lower_bound >= 0 AND predicted_qty >= lower_bound AND upper_bound >= predicted_qty), 
    FOREIGN KEY(forecast_id) REFERENCES forecasts (id) ON DELETE CASCADE, 
    CONSTRAINT uq_forecast_points_date UNIQUE (forecast_id, forecast_date)
);

CREATE INDEX ix_forecast_points_forecast_id ON forecast_points (forecast_id);

CREATE TABLE tax_alert_citations (
    id UUID NOT NULL, 
    alert_id UUID NOT NULL, 
    chunk_id UUID NOT NULL, 
    quote TEXT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(alert_id) REFERENCES tax_alerts (id) ON DELETE CASCADE, 
    FOREIGN KEY(chunk_id) REFERENCES legal_chunks (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_tax_alert_citations UNIQUE (alert_id, chunk_id)
);

CREATE INDEX ix_tax_alert_citations_alert_id ON tax_alert_citations (alert_id);

CREATE INDEX ix_tax_alert_citations_chunk_id ON tax_alert_citations (chunk_id);

CREATE INDEX ix_ai_jobs_type_created ON ai_jobs (job_type, created_at);

CREATE INDEX ix_chat_citations_chunk_id ON chat_citations (chunk_id);

ALTER TABLE chat_citations DROP CONSTRAINT chat_citations_chunk_id_fkey;

ALTER TABLE chat_citations ADD CONSTRAINT chat_citations_chunk_id_fkey FOREIGN KEY(chunk_id) REFERENCES legal_chunks (id) ON DELETE RESTRICT;

ALTER TABLE chat_messages ADD COLUMN review_status VARCHAR(20) DEFAULT 'unreviewed' NOT NULL;

ALTER TABLE chat_messages ADD COLUMN review_reason TEXT;

ALTER TABLE chat_messages ADD COLUMN reply_to_message_id UUID;

CREATE INDEX ix_chat_messages_reply_to_message_id ON chat_messages (reply_to_message_id);

CREATE INDEX ix_chat_messages_review_queue ON chat_messages (review_status, created_at);

CREATE INDEX ix_chat_messages_session_created ON chat_messages (session_id, created_at);

ALTER TABLE chat_messages ADD CONSTRAINT chat_messages_reply_to_message_id_fkey FOREIGN KEY(reply_to_message_id) REFERENCES chat_messages (id) ON DELETE SET NULL;

ALTER TABLE forecasts ADD COLUMN job_id UUID;

ALTER TABLE forecasts ADD COLUMN input_snapshot JSONB DEFAULT '{}'::jsonb NOT NULL;

ALTER TABLE forecasts ALTER COLUMN variant_id SET NOT NULL;

CREATE INDEX ix_forecasts_job_id ON forecasts (job_id);

CREATE INDEX ix_forecasts_variant_run ON forecasts (variant_id, run_date);

ALTER TABLE forecasts ADD CONSTRAINT uq_forecasts_job_variant_horizon UNIQUE (job_id, variant_id, horizon_days);

ALTER TABLE forecasts ADD CONSTRAINT forecasts_job_id_fkey FOREIGN KEY(job_id) REFERENCES ai_jobs (id) ON DELETE RESTRICT;

ALTER TABLE legal_chunks ADD COLUMN document_version_id UUID;

ALTER TABLE legal_chunks ADD COLUMN effective_from DATE;

ALTER TABLE legal_chunks ADD COLUMN effective_to DATE;

CREATE INDEX ix_legal_chunks_document_version_id ON legal_chunks (document_version_id);

ALTER TABLE legal_chunks ADD CONSTRAINT legal_chunks_document_version_id_fkey FOREIGN KEY(document_version_id) REFERENCES legal_document_versions (id) ON DELETE RESTRICT;

ALTER TABLE legal_document_relations ADD COLUMN effective_from DATE;

ALTER TABLE legal_document_relations ADD COLUMN affected_paths JSONB DEFAULT '[]'::jsonb NOT NULL;

ALTER TABLE legal_document_relations ADD CONSTRAINT uq_legal_relations UNIQUE (document_id, related_document_id, relation_type);

ALTER TABLE pricing_suggestions ADD COLUMN job_id UUID;

ALTER TABLE pricing_suggestions ADD COLUMN forecast_id UUID;

ALTER TABLE pricing_suggestions ADD COLUMN input_snapshot JSONB DEFAULT '{}'::jsonb NOT NULL;

ALTER TABLE pricing_suggestions ADD COLUMN feedback_note TEXT;

ALTER TABLE pricing_suggestions ALTER COLUMN variant_id SET NOT NULL;

CREATE INDEX ix_pricing_suggestions_forecast_id ON pricing_suggestions (forecast_id);

CREATE INDEX ix_pricing_suggestions_job_id ON pricing_suggestions (job_id);

CREATE INDEX ix_pricing_variant_run ON pricing_suggestions (variant_id, run_date);

ALTER TABLE pricing_suggestions ADD CONSTRAINT uq_pricing_job_variant_reason UNIQUE (job_id, variant_id, reason_code);

ALTER TABLE pricing_suggestions ADD CONSTRAINT pricing_suggestions_job_id_fkey FOREIGN KEY(job_id) REFERENCES ai_jobs (id) ON DELETE RESTRICT;

ALTER TABLE pricing_suggestions ADD CONSTRAINT pricing_suggestions_forecast_id_fkey FOREIGN KEY(forecast_id) REFERENCES forecasts (id) ON DELETE RESTRICT;

ALTER TABLE restock_suggestions ADD COLUMN job_id UUID;

ALTER TABLE restock_suggestions ADD COLUMN forecast_id UUID;

ALTER TABLE restock_suggestions ADD COLUMN input_snapshot JSONB DEFAULT '{}'::jsonb NOT NULL;

ALTER TABLE restock_suggestions ADD COLUMN handled_by BIGINT;

ALTER TABLE restock_suggestions ADD COLUMN handled_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE restock_suggestions ADD COLUMN feedback_note TEXT;

ALTER TABLE restock_suggestions ALTER COLUMN variant_id SET NOT NULL;

CREATE INDEX ix_restock_suggestions_forecast_id ON restock_suggestions (forecast_id);

CREATE INDEX ix_restock_suggestions_job_id ON restock_suggestions (job_id);

CREATE INDEX ix_restock_variant_run ON restock_suggestions (variant_id, run_date);

ALTER TABLE restock_suggestions ADD CONSTRAINT uq_restock_job_variant UNIQUE (job_id, variant_id);

ALTER TABLE restock_suggestions ADD CONSTRAINT restock_suggestions_job_id_fkey FOREIGN KEY(job_id) REFERENCES ai_jobs (id) ON DELETE RESTRICT;

ALTER TABLE restock_suggestions ADD CONSTRAINT restock_suggestions_forecast_id_fkey FOREIGN KEY(forecast_id) REFERENCES forecasts (id) ON DELETE RESTRICT;

ALTER TABLE tax_alerts ADD COLUMN current_rate NUMERIC(7, 4);

ALTER TABLE tax_alerts ADD COLUMN product_updated_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE tax_alerts ADD COLUMN input_fingerprint VARCHAR(64);

ALTER TABLE tax_alerts ADD COLUMN input_snapshot JSONB DEFAULT '{}'::jsonb NOT NULL;

ALTER TABLE tax_alerts ALTER COLUMN suggested_rate TYPE NUMERIC(7, 4);

CREATE UNIQUE INDEX uq_tax_alerts_open_fingerprint ON tax_alerts (product_id, input_fingerprint) WHERE status = 'open' AND input_fingerprint IS NOT NULL;

ALTER TABLE tax_rules ADD COLUMN legal_version_id UUID;

ALTER TABLE tax_rules ADD COLUMN effective_from DATE;

ALTER TABLE tax_rules ADD COLUMN effective_to DATE;

ALTER TABLE tax_rules ADD COLUMN conditions JSONB DEFAULT '{}'::jsonb NOT NULL;

ALTER TABLE tax_rules ADD COLUMN note TEXT;

CREATE INDEX ix_tax_rules_active_dates ON tax_rules (is_active, effective_from, effective_to);

CREATE INDEX ix_tax_rules_legal_version_id ON tax_rules (legal_version_id);

ALTER TABLE tax_rules ADD CONSTRAINT tax_rules_legal_version_id_fkey FOREIGN KEY(legal_version_id) REFERENCES legal_document_versions (id) ON DELETE RESTRICT;

INSERT INTO legal_document_versions
        (id, document_id, version_no, minio_key, metadata_snapshot, created_at)
        SELECT md5(id::text || '-legacy')::uuid, id, 1, minio_key,
            jsonb_build_object('legacy', true, 'document_number', document_number, 'title', title,
                'document_type', document_type, 'issuer', issuer, 'issued_date', issued_date,
                'effective_from', effective_from, 'effective_to', effective_to, 'source_type', source_type), created_at
        FROM legal_documents;

UPDATE legal_chunks c SET document_version_id = v.id,
        effective_from = d.effective_from, effective_to = d.effective_to
        FROM legal_document_versions v JOIN legal_documents d ON d.id = v.document_id
        WHERE c.document_id = d.id;

UPDATE tax_rules r SET legal_version_id = v.id,
        effective_from = d.effective_from, effective_to = d.effective_to
        FROM legal_document_versions v JOIN legal_documents d ON d.id = v.document_id
        WHERE r.legal_document_id = d.id;

UPDATE chat_messages SET review_status = CASE
        WHEN needs_expert THEN 'pending' ELSE 'unreviewed' END;

ALTER TABLE legal_document_versions ADD CONSTRAINT uq_legal_versions_id_document UNIQUE (id, document_id);

ALTER TABLE legal_chunks ADD CONSTRAINT uq_legal_chunks_id_document UNIQUE (id, document_id);

ALTER TABLE legal_chunks ADD CONSTRAINT fk_legal_chunks_version_document FOREIGN KEY(document_version_id, document_id) REFERENCES legal_document_versions (id, document_id) ON DELETE RESTRICT;

ALTER TABLE legal_chunks ADD CONSTRAINT fk_legal_chunks_parent_document FOREIGN KEY(parent_chunk_id, document_id) REFERENCES legal_chunks (id, document_id);

ALTER TABLE tax_rules ADD CONSTRAINT fk_tax_rules_version_document FOREIGN KEY(legal_version_id, legal_document_id) REFERENCES legal_document_versions (id, document_id) ON DELETE RESTRICT;

ALTER TABLE tax_rules ADD CONSTRAINT ck_tax_rules_version_document CHECK (legal_version_id IS NULL OR legal_document_id IS NOT NULL);

ALTER TABLE ai_jobs ADD CONSTRAINT ck_ai_jobs_progress CHECK (progress >= 0 AND progress <= 100);

ALTER TABLE ai_jobs ADD CONSTRAINT ck_ai_jobs_status CHECK (status IN ('queued', 'running', 'done', 'partial_failed', 'failed'));

ALTER TABLE ai_traces ADD CONSTRAINT ck_ai_traces_metrics CHECK (input_tokens >= 0 AND output_tokens >= 0 AND estimated_cost >= 0 AND duration_ms >= 0);

ALTER TABLE alert_feedback ADD CONSTRAINT ck_alert_feedback_action CHECK (action IN ('confirm', 'dismiss', 'override'));

ALTER TABLE alert_feedback ADD CONSTRAINT ck_alert_feedback_dismiss_reason CHECK (action <> 'dismiss' OR NULLIF(btrim(reason), '') IS NOT NULL);

ALTER TABLE chat_messages ADD CONSTRAINT ck_chat_messages_not_self CHECK (reply_to_message_id IS NULL OR reply_to_message_id <> id);

ALTER TABLE chat_messages ADD CONSTRAINT ck_chat_messages_review_status CHECK (review_status IN ('unreviewed', 'pending', 'approved', 'rejected'));

ALTER TABLE chat_messages ADD CONSTRAINT ck_chat_messages_confidence CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1));

ALTER TABLE chat_messages ADD CONSTRAINT ck_chat_messages_role CHECK (role IN ('user', 'assistant', 'expert'));

ALTER TABLE chat_sessions ADD CONSTRAINT ck_chat_sessions_status CHECK (status IN ('active', 'pending_expert', 'closed'));

ALTER TABLE forecasts ADD CONSTRAINT ck_forecasts_bounds CHECK (lower_bound >= 0 AND forecast_qty >= lower_bound AND upper_bound >= forecast_qty);

ALTER TABLE forecasts ADD CONSTRAINT ck_forecasts_horizon CHECK (horizon_days > 0);

ALTER TABLE forecasts ADD CONSTRAINT ck_forecasts_mape CHECK (mape IS NULL OR mape >= 0);

ALTER TABLE legal_chunks ADD CONSTRAINT ck_legal_chunks_dates CHECK (effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from);

ALTER TABLE legal_chunks ADD CONSTRAINT ck_legal_chunks_counts CHECK (token_count >= 0 AND order_no >= 0);

ALTER TABLE legal_chunks ADD CONSTRAINT ck_legal_chunks_not_self CHECK (parent_chunk_id IS NULL OR parent_chunk_id <> id);

ALTER TABLE legal_document_relations ADD CONSTRAINT ck_legal_relations_type CHECK (relation_type IN ('replaces', 'amends', 'repeals'));

ALTER TABLE legal_document_relations ADD CONSTRAINT ck_legal_relations_not_self CHECK (document_id <> related_document_id);

ALTER TABLE legal_documents ADD CONSTRAINT ck_legal_documents_source CHECK (source_type IN ('legal', 'user_guide'));

ALTER TABLE legal_documents ADD CONSTRAINT ck_legal_documents_dates CHECK (effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from);

ALTER TABLE legal_documents ADD CONSTRAINT ck_legal_documents_chunk_count CHECK (chunk_count >= 0);

ALTER TABLE pricing_suggestions ADD CONSTRAINT ck_pricing_status CHECK (status IN ('open', 'applied', 'dismissed', 'seen', 'stale'));

ALTER TABLE pricing_suggestions ADD CONSTRAINT ck_pricing_prices CHECK ((current_price IS NULL OR current_price >= 0) AND (suggested_price IS NULL OR suggested_price >= 0));

ALTER TABLE restock_suggestions ADD CONSTRAINT ck_restock_quantities CHECK (suggested_qty > 0 AND reorder_point >= 0);

ALTER TABLE restock_suggestions ADD CONSTRAINT ck_restock_status CHECK (status IN ('open', 'ordered', 'dismissed', 'stale'));

ALTER TABLE tax_alerts ADD CONSTRAINT ck_tax_alerts_status CHECK (status IN ('open', 'confirmed', 'dismissed', 'overridden', 'stale'));

ALTER TABLE tax_alerts ADD CONSTRAINT ck_tax_alerts_rate CHECK (suggested_rate IS NULL OR suggested_rate >= 0);

ALTER TABLE tax_alerts ADD CONSTRAINT ck_tax_alerts_severity CHECK (severity IN ('high', 'medium', 'low'));

ALTER TABLE tax_alerts ADD CONSTRAINT ck_tax_alerts_confidence CHECK (confidence >= 0 AND confidence <= 1);

ALTER TABLE tax_alerts ADD CONSTRAINT ck_tax_alerts_source CHECK (source IN ('rule', 'llm'));

ALTER TABLE tax_rules ADD CONSTRAINT ck_tax_rules_type CHECK (rule_type IN ('value_domain', 'category_mapping', 'confirmed'));

ALTER TABLE tax_rules ADD CONSTRAINT ck_tax_rules_dates CHECK (effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from);

ALTER TABLE tax_rules ADD CONSTRAINT ck_tax_rules_priority CHECK (priority >= 0);

UPDATE alembic_version SET version_num='0004' WHERE alembic_version.version_num = '0003';

-- Running upgrade 0004 -> 0005

CREATE INDEX ix_ai_traces_job_id ON ai_traces (job_id);

CREATE INDEX ix_chat_reviews_corrected_message_id ON chat_reviews (corrected_message_id);

CREATE INDEX ix_legal_chunks_parent_chunk_id ON legal_chunks (parent_chunk_id);

CREATE INDEX ix_tax_alerts_job_id ON tax_alerts (job_id);

CREATE INDEX ix_tax_rules_legal_document_id ON tax_rules (legal_document_id);

UPDATE alembic_version SET version_num='0005' WHERE alembic_version.version_num = '0004';

-- Running upgrade 0005 -> 0006

ALTER TABLE chat_messages ADD COLUMN conversation_state JSONB DEFAULT '{}' NOT NULL;

UPDATE alembic_version SET version_num='0006' WHERE alembic_version.version_num = '0005';

-- Running upgrade 0006 -> 0007

ALTER TABLE ai_jobs ADD COLUMN created_by BIGINT;

CREATE INDEX ix_ai_jobs_created_by ON ai_jobs (created_by);

ALTER TABLE ai_jobs ADD COLUMN updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();

UPDATE ai_jobs SET updated_at = coalesce(finished_at, started_at, created_at);

ALTER TABLE ai_jobs ALTER COLUMN updated_at SET NOT NULL;

CREATE INDEX ix_ai_jobs_status_updated ON ai_jobs (status, updated_at);

ALTER TABLE chat_sessions ADD COLUMN locked_until TIMESTAMP WITH TIME ZONE;

CREATE TABLE chat_idempotency_keys (
    principal VARCHAR(100) NOT NULL, 
    key VARCHAR(100) NOT NULL, 
    request_hash VARCHAR(64) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    message_id UUID, 
    response JSONB, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (principal, key), 
    CONSTRAINT ck_chat_idempotency_keys_status CHECK (status IN ('running', 'done'))
);

CREATE INDEX ix_chat_idempotency_keys_expires ON chat_idempotency_keys (expires_at);

UPDATE alembic_version SET version_num='0007' WHERE alembic_version.version_num = '0006';

-- Running upgrade 0007 -> 0008

ALTER TABLE legal_documents ADD CONSTRAINT ck_legal_documents_status CHECK (status IN ('pending', 'in_review', 'active', 'superseded', 'expired', 'failed', 'rejected', 'withdrawn'));

ALTER TABLE legal_chunks ADD CONSTRAINT ck_legal_chunks_status CHECK (status IN ('staged', 'active', 'superseded', 'archived'));

ALTER TABLE legal_document_versions ADD COLUMN review_status VARCHAR(20) DEFAULT 'published' NOT NULL;

ALTER TABLE legal_document_versions ADD COLUMN pending_relations JSONB DEFAULT '[]'::jsonb NOT NULL;

ALTER TABLE legal_document_versions ADD COLUMN ingest_report JSONB DEFAULT '{}'::jsonb NOT NULL;

ALTER TABLE legal_document_versions ADD COLUMN file_hash VARCHAR(64);

ALTER TABLE legal_document_versions ADD COLUMN uploaded_by BIGINT;

ALTER TABLE legal_document_versions ADD COLUMN published_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE legal_document_versions ADD COLUMN published_by BIGINT;

CREATE UNIQUE INDEX uq_legal_versions_file_hash ON legal_document_versions (file_hash) WHERE file_hash IS NOT NULL AND review_status NOT IN ('rejected', 'failed');

ALTER TABLE legal_document_versions ADD CONSTRAINT ck_legal_versions_review_status CHECK (review_status IN ('ingesting', 'in_review', 'published', 'rejected', 'failed'));

CREATE UNIQUE INDEX uq_legal_versions_one_pending ON legal_document_versions (document_id) WHERE review_status IN ('ingesting', 'in_review');

ALTER TABLE legal_documents ADD COLUMN active_version_id UUID;

CREATE INDEX ix_legal_documents_active_version_id ON legal_documents (active_version_id);

ALTER TABLE legal_documents ADD CONSTRAINT fk_legal_documents_active_version FOREIGN KEY(active_version_id, id) REFERENCES legal_document_versions (id, document_id);

UPDATE legal_documents AS d SET active_version_id = s.version_id
        FROM (
            SELECT DISTINCT ON (c.document_id) c.document_id, c.document_version_id AS version_id
            FROM legal_chunks AS c
            JOIN legal_document_versions AS v ON v.id = c.document_version_id
            WHERE c.status = 'active' AND c.document_version_id IS NOT NULL
            ORDER BY c.document_id, v.version_no DESC
        ) AS s
        WHERE d.id = s.document_id;

CREATE TABLE legal_admin_audit (
    id UUID NOT NULL, 
    actor_id BIGINT NOT NULL, 
    actor_roles TEXT[] NOT NULL, 
    action VARCHAR(30) NOT NULL, 
    document_id UUID NOT NULL, 
    version_id UUID, 
    before JSONB, 
    after JSONB, 
    reason TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_legal_admin_audit_action CHECK (action IN ('upload', 'upload_version', 'update_metadata', 'update_relations', 'publish', 'reject', 'restore_version', 'withdraw', 'reinstate', 'delete_draft'))
);

CREATE INDEX ix_legal_admin_audit_document_created ON legal_admin_audit (document_id, created_at);

CREATE INDEX ix_legal_admin_audit_actor_created ON legal_admin_audit (actor_id, created_at);

CREATE INDEX ix_legal_admin_audit_created ON legal_admin_audit (created_at);

UPDATE alembic_version SET version_num='0008' WHERE alembic_version.version_num = '0007';

-- Running upgrade 0008 -> 0009

CREATE TABLE calculator_rules (
    id UUID NOT NULL, 
    tax_type VARCHAR(20) NOT NULL, 
    rule_key VARCHAR(80) NOT NULL, 
    value NUMERIC(20, 6), 
    unit VARCHAR(10) NOT NULL, 
    conditions JSONB DEFAULT '{}'::jsonb NOT NULL, 
    period_from INTEGER NOT NULL, 
    period_to INTEGER, 
    legal_document_id UUID NOT NULL, 
    verified_version_id UUID NOT NULL, 
    verified_relation_ids JSONB DEFAULT '[]'::jsonb NOT NULL, 
    structure_path VARCHAR(512) NOT NULL, 
    chunk_id UUID NOT NULL, 
    source_quote TEXT NOT NULL, 
    status VARCHAR(30) NOT NULL, 
    review_reason TEXT, 
    verified_by BIGINT, 
    verified_at TIMESTAMP WITH TIME ZONE, 
    created_by BIGINT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(legal_document_id) REFERENCES legal_documents (id) ON DELETE RESTRICT, 
    FOREIGN KEY(chunk_id) REFERENCES legal_chunks (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_calculator_rules_version_document FOREIGN KEY(verified_version_id, legal_document_id) REFERENCES legal_document_versions (id, document_id) ON DELETE RESTRICT, 
    CONSTRAINT ck_calculator_rules_tax_type CHECK (tax_type IN ('CIT')), 
    CONSTRAINT ck_calculator_rules_unit CHECK (unit IN ('rate', 'vnd', 'none')), 
    CONSTRAINT ck_calculator_rules_status CHECK (status IN ('active', 'needs_reverification', 'retired')), 
    CONSTRAINT ck_calculator_rules_period CHECK (period_to IS NULL OR period_to >= period_from)
);

CREATE INDEX ix_calculator_rules_legal_document_id ON calculator_rules (legal_document_id);

CREATE INDEX ix_calculator_rules_type_status_period ON calculator_rules (tax_type, status, period_from);

CREATE TABLE calculator_rule_audit (
    id UUID NOT NULL, 
    actor_id BIGINT NOT NULL, 
    actor_roles TEXT[] NOT NULL, 
    action VARCHAR(20) NOT NULL, 
    rule_id UUID NOT NULL, 
    before JSONB, 
    after JSONB, 
    reason TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_calculator_rule_audit_action CHECK (action IN ('create', 'confirm', 'retire', 'flag'))
);

CREATE INDEX ix_calculator_rule_audit_rule_created ON calculator_rule_audit (rule_id, created_at);

UPDATE alembic_version SET version_num='0009' WHERE alembic_version.version_num = '0008';

-- Running upgrade 0009 -> 0010

CREATE TABLE user_memories (
    id UUID NOT NULL, 
    user_id BIGINT NOT NULL, 
    kind VARCHAR(20) NOT NULL, 
    content TEXT NOT NULL, 
    value JSONB DEFAULT '{}'::jsonb NOT NULL, 
    quote TEXT, 
    source_message_id UUID, 
    embedding VECTOR(1024), 
    status VARCHAR(20) DEFAULT 'active' NOT NULL, 
    superseded_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    last_used_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(source_message_id) REFERENCES chat_messages (id) ON DELETE SET NULL, 
    FOREIGN KEY(superseded_by) REFERENCES user_memories (id) ON DELETE SET NULL, 
    CONSTRAINT ck_user_memories_kind CHECK (kind IN ('address', 'preference', 'fact', 'correction')), 
    CONSTRAINT ck_user_memories_status CHECK (status IN ('active', 'superseded')), 
    CONSTRAINT ck_user_memories_content CHECK (char_length(content) BETWEEN 1 AND 500)
);

CREATE INDEX ix_user_memories_user_status_kind ON user_memories (user_id, status, kind);

CREATE INDEX ix_user_memories_source_message_id ON user_memories (source_message_id);

CREATE INDEX ix_user_memories_superseded_by ON user_memories (superseded_by);

CREATE TABLE user_memory_settings (
    user_id BIGINT NOT NULL, 
    enabled BOOLEAN DEFAULT true NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (user_id)
);

UPDATE alembic_version SET version_num='0010' WHERE alembic_version.version_num = '0009';

-- Running upgrade 0010 -> 0011

CREATE TABLE answer_cases (
    id UUID NOT NULL, 
    message_id UUID, 
    question TEXT NOT NULL, 
    wrong_answer TEXT NOT NULL, 
    corrected_answer TEXT NOT NULL, 
    reason TEXT, 
    embedding VECTOR(1024), 
    status VARCHAR(20) DEFAULT 'active' NOT NULL, 
    created_by BIGINT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(message_id) REFERENCES chat_messages (id) ON DELETE SET NULL, 
    CONSTRAINT ck_answer_cases_status CHECK (status IN ('active', 'retired'))
);

CREATE UNIQUE INDEX ix_answer_cases_message_id ON answer_cases (message_id);

CREATE INDEX ix_answer_cases_status ON answer_cases (status);

UPDATE alembic_version SET version_num='0011' WHERE alembic_version.version_num = '0010';

-- Running upgrade 0011 -> 0012

ALTER TABLE user_memories ADD COLUMN topic VARCHAR(40);

ALTER TABLE user_memories ADD COLUMN evidence JSONB DEFAULT '{}'::jsonb NOT NULL;

ALTER TABLE user_memories DROP CONSTRAINT ck_user_memories_kind;

ALTER TABLE user_memories ADD CONSTRAINT ck_user_memories_kind CHECK (kind IN ('address', 'preference', 'fact', 'correction', 'habit'));

ALTER TABLE chat_messages ADD COLUMN embedding VECTOR(1024);

UPDATE alembic_version SET version_num='0012' WHERE alembic_version.version_num = '0011';

-- Running upgrade 0012 -> 0013

ALTER TABLE legal_document_versions ADD COLUMN outline JSONB DEFAULT '{}'::jsonb NOT NULL;

UPDATE alembic_version SET version_num='0013' WHERE alembic_version.version_num = '0012';

-- Running upgrade 0013 -> 0014

CREATE TABLE corpus_suggestions (
    id UUID NOT NULL, 
    document_number VARCHAR(100) NOT NULL, 
    title TEXT NOT NULL, 
    url TEXT NOT NULL, 
    domain VARCHAR(255) NOT NULL, 
    kind VARCHAR(20) NOT NULL, 
    seen_count INTEGER DEFAULT 1 NOT NULL, 
    first_seen_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    status VARCHAR(20) DEFAULT 'open' NOT NULL, 
    handled_by BIGINT, 
    handled_at TIMESTAMP WITH TIME ZONE, 
    note TEXT, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_corpus_suggestions_status CHECK (status IN ('open', 'dismissed', 'ingested')), 
    CONSTRAINT ck_corpus_suggestions_kind CHECK (kind IN ('official', 'secondary')), 
    CONSTRAINT ck_corpus_suggestions_seen_count CHECK (seen_count >= 1)
);

CREATE UNIQUE INDEX uq_corpus_suggestions_open_number ON corpus_suggestions (document_number) WHERE status = 'open';

CREATE INDEX ix_corpus_suggestions_status_seen ON corpus_suggestions (status, seen_count);

UPDATE alembic_version SET version_num='0014' WHERE alembic_version.version_num = '0013';

-- Running upgrade 0014 -> 0015

CREATE TABLE agent_actions (
    id UUID NOT NULL, 
    session_id VARCHAR(100) NOT NULL, 
    turn_id UUID NOT NULL, 
    message_id UUID, 
    user_id BIGINT, 
    label VARCHAR(8) NOT NULL, 
    kind VARCHAR(40) NOT NULL, 
    target_key VARCHAR(60) NOT NULL, 
    target JSONB NOT NULL, 
    before JSONB NOT NULL, 
    after JSONB NOT NULL, 
    evidence JSONB DEFAULT '[]'::jsonb NOT NULL, 
    status VARCHAR(20) DEFAULT 'proposed' NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    claim_token UUID, 
    claimed_at TIMESTAMP WITH TIME ZONE, 
    claimed_by BIGINT, 
    outcome VARCHAR(20), 
    applied_at TIMESTAMP WITH TIME ZONE, 
    undo_until TIMESTAMP WITH TIME ZONE, 
    undone_at TIMESTAMP WITH TIME ZONE, 
    result_detail TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_agent_actions_kind CHECK (kind IN ('set_product_tax_category', 'update_company_tax_profile')), 
    CONSTRAINT ck_agent_actions_status CHECK (status IN ('proposed', 'expired', 'dismissed', 'superseded', 'claimed', 'applied', 'stale', 'failed', 'undo_claimed', 'undone')), 
    CONSTRAINT ck_agent_actions_outcome CHECK (outcome IS NULL OR outcome IN ('applied', 'stale', 'failed', 'undone', 'undo_stale', 'undo_failed')), 
    FOREIGN KEY(session_id) REFERENCES chat_sessions (id) ON DELETE CASCADE, 
    FOREIGN KEY(message_id) REFERENCES chat_messages (id) ON DELETE SET NULL
);

CREATE INDEX ix_agent_actions_session ON agent_actions (session_id, turn_id);

CREATE INDEX ix_agent_actions_message ON agent_actions (message_id);

CREATE INDEX ix_agent_actions_user_status ON agent_actions (user_id, status);

CREATE UNIQUE INDEX uq_agent_actions_open_target ON agent_actions (session_id, kind, target_key) WHERE status = 'proposed';

UPDATE alembic_version SET version_num='0015' WHERE alembic_version.version_num = '0014';

-- Running upgrade 0015 -> 0016

DROP TABLE forecast_points;

DROP TABLE restock_suggestions;

DROP TABLE pricing_suggestions;

DROP TABLE forecasts;

UPDATE alembic_version SET version_num='0016' WHERE alembic_version.version_num = '0015';

-- Running upgrade 0016 -> 0017

CREATE TABLE chat_files (
    id UUID NOT NULL, 
    session_id VARCHAR(100) NOT NULL, 
    user_id BIGINT, 
    name VARCHAR(255) NOT NULL, 
    kind VARCHAR(20) NOT NULL, 
    pages INTEGER, 
    chars INTEGER NOT NULL, 
    content TEXT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_chat_files_kind CHECK (kind IN ('text', 'sheet', 'image', 'scan')), 
    CONSTRAINT ck_chat_files_chars CHECK (chars >= 0), 
    FOREIGN KEY(session_id) REFERENCES chat_sessions (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_files_session_id ON chat_files (session_id);

UPDATE alembic_version SET version_num='0017' WHERE alembic_version.version_num = '0016';

-- Running upgrade 0017 -> 0018

UPDATE alembic_version SET version_num='0018' WHERE alembic_version.version_num = '0017';

-- Running upgrade 0018 -> 0019

ALTER TABLE tax_alerts ALTER COLUMN confidence DROP NOT NULL;

UPDATE alembic_version SET version_num='0019' WHERE alembic_version.version_num = '0018';

COMMIT;

