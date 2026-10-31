"""Preserve legal evidence and enforce AI business data integrity.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Never invent variant IDs: one product can have several SKUs.
    for table in ("forecasts", "restock_suggestions", "pricing_suggestions"):
        op.execute(
            sa.text(f"""DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM {table} WHERE variant_id IS NULL) THEN
                RAISE EXCEPTION '0004: fill {table}.variant_id from verified ERP mappings before upgrading';
            END IF;
        END $$;""")
        )

    op.create_table(
        "ai_settings",
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.BigInteger(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_table(
        "legal_document_versions",
        sa.Column("id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("document_id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("minio_key", sa.String(length=512), nullable=False),
        sa.Column(
            "metadata_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("version_no > 0", name="ck_legal_versions_number"),
        sa.ForeignKeyConstraint(["document_id"], ["legal_documents.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "version_no", name="uq_legal_versions_number"),
    )
    op.create_index(
        op.f("ix_legal_document_versions_document_id"), "legal_document_versions", ["document_id"], unique=False
    )
    op.create_table(
        "chat_reviews",
        sa.Column("id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("message_id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("corrected_message_id", sa.UUID(as_uuid=False), nullable=True),
        sa.Column("reviewer_id", sa.BigInteger(), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "decision <> 'rejected' OR NULLIF(btrim(reason), '') IS NOT NULL", name="ck_chat_reviews_reject_reason"
        ),
        sa.CheckConstraint("decision IN ('approved', 'rejected')", name="ck_chat_reviews_decision"),
        sa.ForeignKeyConstraint(["corrected_message_id"], ["chat_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["message_id"], ["chat_messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_chat_reviews_message_id"), "chat_reviews", ["message_id"], unique=False)
    op.create_table(
        "forecast_points",
        sa.Column("id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("forecast_id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("forecast_date", sa.Date(), nullable=False),
        sa.Column("predicted_qty", sa.Float(), nullable=False),
        sa.Column("lower_bound", sa.Float(), nullable=False),
        sa.Column("upper_bound", sa.Float(), nullable=False),
        sa.CheckConstraint(
            "lower_bound >= 0 AND predicted_qty >= lower_bound AND upper_bound >= predicted_qty",
            name="ck_forecast_points_bounds",
        ),
        sa.ForeignKeyConstraint(["forecast_id"], ["forecasts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("forecast_id", "forecast_date", name="uq_forecast_points_date"),
    )
    op.create_index(op.f("ix_forecast_points_forecast_id"), "forecast_points", ["forecast_id"], unique=False)
    op.create_table(
        "tax_alert_citations",
        sa.Column("id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("alert_id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("chunk_id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["alert_id"], ["tax_alerts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["chunk_id"], ["legal_chunks.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("alert_id", "chunk_id", name="uq_tax_alert_citations"),
    )
    op.create_index(op.f("ix_tax_alert_citations_alert_id"), "tax_alert_citations", ["alert_id"], unique=False)
    op.create_index(op.f("ix_tax_alert_citations_chunk_id"), "tax_alert_citations", ["chunk_id"], unique=False)
    op.create_index("ix_ai_jobs_type_created", "ai_jobs", ["job_type", "created_at"], unique=False)
    op.create_index(op.f("ix_chat_citations_chunk_id"), "chat_citations", ["chunk_id"], unique=False)
    op.drop_constraint(op.f("chat_citations_chunk_id_fkey"), "chat_citations", type_="foreignkey")
    op.create_foreign_key(
        "chat_citations_chunk_id_fkey", "chat_citations", "legal_chunks", ["chunk_id"], ["id"], ondelete="RESTRICT"
    )
    op.add_column(
        "chat_messages", sa.Column("review_status", sa.String(length=20), server_default="unreviewed", nullable=False)
    )
    op.add_column("chat_messages", sa.Column("review_reason", sa.Text(), nullable=True))
    op.add_column("chat_messages", sa.Column("reply_to_message_id", sa.UUID(as_uuid=False), nullable=True))
    op.create_index(
        op.f("ix_chat_messages_reply_to_message_id"), "chat_messages", ["reply_to_message_id"], unique=False
    )
    op.create_index("ix_chat_messages_review_queue", "chat_messages", ["review_status", "created_at"], unique=False)
    op.create_index("ix_chat_messages_session_created", "chat_messages", ["session_id", "created_at"], unique=False)
    op.create_foreign_key(
        "chat_messages_reply_to_message_id_fkey",
        "chat_messages",
        "chat_messages",
        ["reply_to_message_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column("forecasts", sa.Column("job_id", sa.UUID(as_uuid=False), nullable=True))
    op.add_column(
        "forecasts",
        sa.Column(
            "input_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.alter_column("forecasts", "variant_id", existing_type=sa.BIGINT(), nullable=False)
    op.create_index(op.f("ix_forecasts_job_id"), "forecasts", ["job_id"], unique=False)
    op.create_index("ix_forecasts_variant_run", "forecasts", ["variant_id", "run_date"], unique=False)
    op.create_unique_constraint(
        "uq_forecasts_job_variant_horizon", "forecasts", ["job_id", "variant_id", "horizon_days"]
    )
    op.create_foreign_key("forecasts_job_id_fkey", "forecasts", "ai_jobs", ["job_id"], ["id"], ondelete="RESTRICT")
    op.add_column("legal_chunks", sa.Column("document_version_id", sa.UUID(as_uuid=False), nullable=True))
    op.add_column("legal_chunks", sa.Column("effective_from", sa.Date(), nullable=True))
    op.add_column("legal_chunks", sa.Column("effective_to", sa.Date(), nullable=True))
    op.create_index(op.f("ix_legal_chunks_document_version_id"), "legal_chunks", ["document_version_id"], unique=False)
    op.create_foreign_key(
        "legal_chunks_document_version_id_fkey",
        "legal_chunks",
        "legal_document_versions",
        ["document_version_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column("legal_document_relations", sa.Column("effective_from", sa.Date(), nullable=True))
    op.add_column(
        "legal_document_relations",
        sa.Column(
            "affected_paths",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.create_unique_constraint(
        "uq_legal_relations", "legal_document_relations", ["document_id", "related_document_id", "relation_type"]
    )
    op.add_column("pricing_suggestions", sa.Column("job_id", sa.UUID(as_uuid=False), nullable=True))
    op.add_column("pricing_suggestions", sa.Column("forecast_id", sa.UUID(as_uuid=False), nullable=True))
    op.add_column(
        "pricing_suggestions",
        sa.Column(
            "input_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column("pricing_suggestions", sa.Column("feedback_note", sa.Text(), nullable=True))
    op.alter_column("pricing_suggestions", "variant_id", existing_type=sa.BIGINT(), nullable=False)
    op.create_index(op.f("ix_pricing_suggestions_forecast_id"), "pricing_suggestions", ["forecast_id"], unique=False)
    op.create_index(op.f("ix_pricing_suggestions_job_id"), "pricing_suggestions", ["job_id"], unique=False)
    op.create_index("ix_pricing_variant_run", "pricing_suggestions", ["variant_id", "run_date"], unique=False)
    op.create_unique_constraint(
        "uq_pricing_job_variant_reason", "pricing_suggestions", ["job_id", "variant_id", "reason_code"]
    )
    op.create_foreign_key(
        "pricing_suggestions_job_id_fkey", "pricing_suggestions", "ai_jobs", ["job_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_foreign_key(
        "pricing_suggestions_forecast_id_fkey",
        "pricing_suggestions",
        "forecasts",
        ["forecast_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column("restock_suggestions", sa.Column("job_id", sa.UUID(as_uuid=False), nullable=True))
    op.add_column("restock_suggestions", sa.Column("forecast_id", sa.UUID(as_uuid=False), nullable=True))
    op.add_column(
        "restock_suggestions",
        sa.Column(
            "input_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column("restock_suggestions", sa.Column("handled_by", sa.BigInteger(), nullable=True))
    op.add_column("restock_suggestions", sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("restock_suggestions", sa.Column("feedback_note", sa.Text(), nullable=True))
    op.alter_column("restock_suggestions", "variant_id", existing_type=sa.BIGINT(), nullable=False)
    op.create_index(op.f("ix_restock_suggestions_forecast_id"), "restock_suggestions", ["forecast_id"], unique=False)
    op.create_index(op.f("ix_restock_suggestions_job_id"), "restock_suggestions", ["job_id"], unique=False)
    op.create_index("ix_restock_variant_run", "restock_suggestions", ["variant_id", "run_date"], unique=False)
    op.create_unique_constraint("uq_restock_job_variant", "restock_suggestions", ["job_id", "variant_id"])
    op.create_foreign_key(
        "restock_suggestions_job_id_fkey", "restock_suggestions", "ai_jobs", ["job_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_foreign_key(
        "restock_suggestions_forecast_id_fkey",
        "restock_suggestions",
        "forecasts",
        ["forecast_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column("tax_alerts", sa.Column("current_rate", sa.Numeric(precision=7, scale=4), nullable=True))
    op.add_column("tax_alerts", sa.Column("product_updated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tax_alerts", sa.Column("input_fingerprint", sa.String(length=64), nullable=True))
    op.add_column(
        "tax_alerts",
        sa.Column(
            "input_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.alter_column(
        "tax_alerts",
        "suggested_rate",
        existing_type=sa.DOUBLE_PRECISION(precision=53),
        type_=sa.Numeric(precision=7, scale=4),
        existing_nullable=True,
    )
    op.create_index(
        "uq_tax_alerts_open_fingerprint",
        "tax_alerts",
        ["product_id", "input_fingerprint"],
        unique=True,
        postgresql_where=sa.text("status = 'open' AND input_fingerprint IS NOT NULL"),
    )
    op.add_column("tax_rules", sa.Column("legal_version_id", sa.UUID(as_uuid=False), nullable=True))
    op.add_column("tax_rules", sa.Column("effective_from", sa.Date(), nullable=True))
    op.add_column("tax_rules", sa.Column("effective_to", sa.Date(), nullable=True))
    op.add_column(
        "tax_rules",
        sa.Column(
            "conditions", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
    )
    op.add_column("tax_rules", sa.Column("note", sa.Text(), nullable=True))
    op.create_index(
        "ix_tax_rules_active_dates", "tax_rules", ["is_active", "effective_from", "effective_to"], unique=False
    )
    op.create_index(op.f("ix_tax_rules_legal_version_id"), "tax_rules", ["legal_version_id"], unique=False)
    op.create_foreign_key(
        "tax_rules_legal_version_id_fkey",
        "tax_rules",
        "legal_document_versions",
        ["legal_version_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    # Preserve all old chunk IDs; legacy metadata cannot reconstruct earlier source files.
    op.execute("""INSERT INTO legal_document_versions
        (id, document_id, version_no, minio_key, metadata_snapshot, created_at)
        SELECT md5(id::text || '-legacy')::uuid, id, 1, minio_key,
            jsonb_build_object('legacy', true, 'document_number', document_number, 'title', title,
                'document_type', document_type, 'issuer', issuer, 'issued_date', issued_date,
                'effective_from', effective_from, 'effective_to', effective_to, 'source_type', source_type), created_at
        FROM legal_documents""")
    op.execute("""UPDATE legal_chunks c SET document_version_id = v.id,
        effective_from = d.effective_from, effective_to = d.effective_to
        FROM legal_document_versions v JOIN legal_documents d ON d.id = v.document_id
        WHERE c.document_id = d.id""")
    op.execute("""UPDATE tax_rules r SET legal_version_id = v.id,
        effective_from = d.effective_from, effective_to = d.effective_to
        FROM legal_document_versions v JOIN legal_documents d ON d.id = v.document_id
        WHERE r.legal_document_id = d.id""")
    # Historical reviewer timestamps do not prove approval; don't fabricate review decisions.
    op.execute("""UPDATE chat_messages SET review_status = CASE
        WHEN needs_expert THEN 'pending' ELSE 'unreviewed' END""")
    op.create_unique_constraint("uq_legal_versions_id_document", "legal_document_versions", ["id", "document_id"])
    op.create_unique_constraint("uq_legal_chunks_id_document", "legal_chunks", ["id", "document_id"])
    op.create_foreign_key(
        "fk_legal_chunks_version_document",
        "legal_chunks",
        "legal_document_versions",
        ["document_version_id", "document_id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_legal_chunks_parent_document",
        "legal_chunks",
        "legal_chunks",
        ["parent_chunk_id", "document_id"],
        ["id", "document_id"],
    )
    op.create_foreign_key(
        "fk_tax_rules_version_document",
        "tax_rules",
        "legal_document_versions",
        ["legal_version_id", "legal_document_id"],
        ["id", "document_id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_tax_rules_version_document", "tax_rules", "legal_version_id IS NULL OR legal_document_id IS NOT NULL"
    )
    op.create_check_constraint("ck_ai_jobs_progress", "ai_jobs", "progress >= 0 AND progress <= 100")
    op.create_check_constraint(
        "ck_ai_jobs_status", "ai_jobs", "status IN ('queued', 'running', 'done', 'partial_failed', 'failed')"
    )
    op.create_check_constraint(
        "ck_ai_traces_metrics",
        "ai_traces",
        "input_tokens >= 0 AND output_tokens >= 0 AND estimated_cost >= 0 AND duration_ms >= 0",
    )
    op.create_check_constraint(
        "ck_alert_feedback_action", "alert_feedback", "action IN ('confirm', 'dismiss', 'override')"
    )
    op.create_check_constraint(
        "ck_alert_feedback_dismiss_reason",
        "alert_feedback",
        "action <> 'dismiss' OR NULLIF(btrim(reason), '') IS NOT NULL",
    )
    op.create_check_constraint(
        "ck_chat_messages_not_self", "chat_messages", "reply_to_message_id IS NULL OR reply_to_message_id <> id"
    )
    op.create_check_constraint(
        "ck_chat_messages_review_status",
        "chat_messages",
        "review_status IN ('unreviewed', 'pending', 'approved', 'rejected')",
    )
    op.create_check_constraint(
        "ck_chat_messages_confidence", "chat_messages", "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)"
    )
    op.create_check_constraint("ck_chat_messages_role", "chat_messages", "role IN ('user', 'assistant', 'expert')")
    op.create_check_constraint(
        "ck_chat_sessions_status", "chat_sessions", "status IN ('active', 'pending_expert', 'closed')"
    )
    op.create_check_constraint(
        "ck_forecasts_bounds",
        "forecasts",
        "lower_bound >= 0 AND forecast_qty >= lower_bound AND upper_bound >= forecast_qty",
    )
    op.create_check_constraint("ck_forecasts_horizon", "forecasts", "horizon_days > 0")
    op.create_check_constraint("ck_forecasts_mape", "forecasts", "mape IS NULL OR mape >= 0")
    op.create_check_constraint(
        "ck_legal_chunks_dates",
        "legal_chunks",
        "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
    )
    op.create_check_constraint("ck_legal_chunks_counts", "legal_chunks", "token_count >= 0 AND order_no >= 0")
    op.create_check_constraint(
        "ck_legal_chunks_not_self", "legal_chunks", "parent_chunk_id IS NULL OR parent_chunk_id <> id"
    )
    op.create_check_constraint(
        "ck_legal_relations_type", "legal_document_relations", "relation_type IN ('replaces', 'amends', 'repeals')"
    )
    op.create_check_constraint(
        "ck_legal_relations_not_self", "legal_document_relations", "document_id <> related_document_id"
    )
    op.create_check_constraint("ck_legal_documents_source", "legal_documents", "source_type IN ('legal', 'user_guide')")
    op.create_check_constraint(
        "ck_legal_documents_dates",
        "legal_documents",
        "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
    )
    op.create_check_constraint("ck_legal_documents_chunk_count", "legal_documents", "chunk_count >= 0")
    op.create_check_constraint(
        "ck_pricing_status", "pricing_suggestions", "status IN ('open', 'applied', 'dismissed', 'seen', 'stale')"
    )
    op.create_check_constraint(
        "ck_pricing_prices",
        "pricing_suggestions",
        "(current_price IS NULL OR current_price >= 0) AND (suggested_price IS NULL OR suggested_price >= 0)",
    )
    op.create_check_constraint(
        "ck_restock_quantities", "restock_suggestions", "suggested_qty > 0 AND reorder_point >= 0"
    )
    op.create_check_constraint(
        "ck_restock_status", "restock_suggestions", "status IN ('open', 'ordered', 'dismissed', 'stale')"
    )
    op.create_check_constraint(
        "ck_tax_alerts_status", "tax_alerts", "status IN ('open', 'confirmed', 'dismissed', 'overridden', 'stale')"
    )
    op.create_check_constraint("ck_tax_alerts_rate", "tax_alerts", "suggested_rate IS NULL OR suggested_rate >= 0")
    op.create_check_constraint("ck_tax_alerts_severity", "tax_alerts", "severity IN ('high', 'medium', 'low')")
    op.create_check_constraint("ck_tax_alerts_confidence", "tax_alerts", "confidence >= 0 AND confidence <= 1")
    op.create_check_constraint("ck_tax_alerts_source", "tax_alerts", "source IN ('rule', 'llm')")
    op.create_check_constraint(
        "ck_tax_rules_type", "tax_rules", "rule_type IN ('value_domain', 'category_mapping', 'confirmed')"
    )
    op.create_check_constraint(
        "ck_tax_rules_dates",
        "tax_rules",
        "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
    )
    op.create_check_constraint("ck_tax_rules_priority", "tax_rules", "priority >= 0")


def downgrade() -> None:
    # Back up first: downgrade removes the new version/review history.
    op.drop_constraint("ck_tax_rules_version_document", "tax_rules", type_="check")
    op.drop_constraint("fk_tax_rules_version_document", "tax_rules", type_="foreignkey")
    op.drop_constraint("fk_legal_chunks_parent_document", "legal_chunks", type_="foreignkey")
    op.drop_constraint("fk_legal_chunks_version_document", "legal_chunks", type_="foreignkey")
    op.drop_constraint("uq_legal_chunks_id_document", "legal_chunks", type_="unique")
    op.drop_constraint("uq_legal_versions_id_document", "legal_document_versions", type_="unique")
    op.drop_constraint("ck_ai_jobs_progress", "ai_jobs", type_="check")
    op.drop_constraint("ck_ai_jobs_status", "ai_jobs", type_="check")
    op.drop_constraint("ck_ai_traces_metrics", "ai_traces", type_="check")
    op.drop_constraint("ck_alert_feedback_action", "alert_feedback", type_="check")
    op.drop_constraint("ck_alert_feedback_dismiss_reason", "alert_feedback", type_="check")
    op.drop_constraint("ck_chat_messages_not_self", "chat_messages", type_="check")
    op.drop_constraint("ck_chat_messages_review_status", "chat_messages", type_="check")
    op.drop_constraint("ck_chat_messages_confidence", "chat_messages", type_="check")
    op.drop_constraint("ck_chat_messages_role", "chat_messages", type_="check")
    op.drop_constraint("ck_chat_sessions_status", "chat_sessions", type_="check")
    op.drop_constraint("ck_forecasts_bounds", "forecasts", type_="check")
    op.drop_constraint("ck_forecasts_horizon", "forecasts", type_="check")
    op.drop_constraint("ck_forecasts_mape", "forecasts", type_="check")
    op.drop_constraint("ck_legal_chunks_dates", "legal_chunks", type_="check")
    op.drop_constraint("ck_legal_chunks_counts", "legal_chunks", type_="check")
    op.drop_constraint("ck_legal_chunks_not_self", "legal_chunks", type_="check")
    op.drop_constraint("ck_legal_relations_type", "legal_document_relations", type_="check")
    op.drop_constraint("ck_legal_relations_not_self", "legal_document_relations", type_="check")
    op.drop_constraint("ck_legal_documents_source", "legal_documents", type_="check")
    op.drop_constraint("ck_legal_documents_dates", "legal_documents", type_="check")
    op.drop_constraint("ck_legal_documents_chunk_count", "legal_documents", type_="check")
    op.drop_constraint("ck_pricing_status", "pricing_suggestions", type_="check")
    op.drop_constraint("ck_pricing_prices", "pricing_suggestions", type_="check")
    op.drop_constraint("ck_restock_quantities", "restock_suggestions", type_="check")
    op.drop_constraint("ck_restock_status", "restock_suggestions", type_="check")
    op.drop_constraint("ck_tax_alerts_status", "tax_alerts", type_="check")
    op.drop_constraint("ck_tax_alerts_rate", "tax_alerts", type_="check")
    op.drop_constraint("ck_tax_alerts_severity", "tax_alerts", type_="check")
    op.drop_constraint("ck_tax_alerts_confidence", "tax_alerts", type_="check")
    op.drop_constraint("ck_tax_alerts_source", "tax_alerts", type_="check")
    op.drop_constraint("ck_tax_rules_type", "tax_rules", type_="check")
    op.drop_constraint("ck_tax_rules_dates", "tax_rules", type_="check")
    op.drop_constraint("ck_tax_rules_priority", "tax_rules", type_="check")

    op.drop_constraint("tax_rules_legal_version_id_fkey", "tax_rules", type_="foreignkey")
    op.drop_index(op.f("ix_tax_rules_legal_version_id"), table_name="tax_rules")
    op.drop_index("ix_tax_rules_active_dates", table_name="tax_rules")
    op.drop_column("tax_rules", "note")
    op.drop_column("tax_rules", "conditions")
    op.drop_column("tax_rules", "effective_to")
    op.drop_column("tax_rules", "effective_from")
    op.drop_column("tax_rules", "legal_version_id")
    op.drop_index(
        "uq_tax_alerts_open_fingerprint",
        table_name="tax_alerts",
        postgresql_where=sa.text("status = 'open' AND input_fingerprint IS NOT NULL"),
    )
    op.alter_column(
        "tax_alerts",
        "suggested_rate",
        existing_type=sa.Numeric(precision=7, scale=4),
        type_=sa.DOUBLE_PRECISION(precision=53),
        existing_nullable=True,
    )
    op.drop_column("tax_alerts", "input_snapshot")
    op.drop_column("tax_alerts", "input_fingerprint")
    op.drop_column("tax_alerts", "product_updated_at")
    op.drop_column("tax_alerts", "current_rate")
    op.drop_constraint("restock_suggestions_forecast_id_fkey", "restock_suggestions", type_="foreignkey")
    op.drop_constraint("restock_suggestions_job_id_fkey", "restock_suggestions", type_="foreignkey")
    op.drop_constraint("uq_restock_job_variant", "restock_suggestions", type_="unique")
    op.drop_index("ix_restock_variant_run", table_name="restock_suggestions")
    op.drop_index(op.f("ix_restock_suggestions_job_id"), table_name="restock_suggestions")
    op.drop_index(op.f("ix_restock_suggestions_forecast_id"), table_name="restock_suggestions")
    op.alter_column("restock_suggestions", "variant_id", existing_type=sa.BIGINT(), nullable=True)
    op.drop_column("restock_suggestions", "feedback_note")
    op.drop_column("restock_suggestions", "handled_at")
    op.drop_column("restock_suggestions", "handled_by")
    op.drop_column("restock_suggestions", "input_snapshot")
    op.drop_column("restock_suggestions", "forecast_id")
    op.drop_column("restock_suggestions", "job_id")
    op.drop_constraint("pricing_suggestions_forecast_id_fkey", "pricing_suggestions", type_="foreignkey")
    op.drop_constraint("pricing_suggestions_job_id_fkey", "pricing_suggestions", type_="foreignkey")
    op.drop_constraint("uq_pricing_job_variant_reason", "pricing_suggestions", type_="unique")
    op.drop_index("ix_pricing_variant_run", table_name="pricing_suggestions")
    op.drop_index(op.f("ix_pricing_suggestions_job_id"), table_name="pricing_suggestions")
    op.drop_index(op.f("ix_pricing_suggestions_forecast_id"), table_name="pricing_suggestions")
    op.alter_column("pricing_suggestions", "variant_id", existing_type=sa.BIGINT(), nullable=True)
    op.drop_column("pricing_suggestions", "feedback_note")
    op.drop_column("pricing_suggestions", "input_snapshot")
    op.drop_column("pricing_suggestions", "forecast_id")
    op.drop_column("pricing_suggestions", "job_id")
    op.drop_constraint("uq_legal_relations", "legal_document_relations", type_="unique")
    op.drop_column("legal_document_relations", "affected_paths")
    op.drop_column("legal_document_relations", "effective_from")
    op.drop_constraint("legal_chunks_document_version_id_fkey", "legal_chunks", type_="foreignkey")
    op.drop_index(op.f("ix_legal_chunks_document_version_id"), table_name="legal_chunks")
    op.drop_column("legal_chunks", "effective_to")
    op.drop_column("legal_chunks", "effective_from")
    op.drop_column("legal_chunks", "document_version_id")
    op.drop_constraint("forecasts_job_id_fkey", "forecasts", type_="foreignkey")
    op.drop_constraint("uq_forecasts_job_variant_horizon", "forecasts", type_="unique")
    op.drop_index("ix_forecasts_variant_run", table_name="forecasts")
    op.drop_index(op.f("ix_forecasts_job_id"), table_name="forecasts")
    op.alter_column("forecasts", "variant_id", existing_type=sa.BIGINT(), nullable=True)
    op.drop_column("forecasts", "input_snapshot")
    op.drop_column("forecasts", "job_id")
    op.drop_constraint("chat_messages_reply_to_message_id_fkey", "chat_messages", type_="foreignkey")
    op.drop_index("ix_chat_messages_session_created", table_name="chat_messages")
    op.drop_index("ix_chat_messages_review_queue", table_name="chat_messages")
    op.drop_index(op.f("ix_chat_messages_reply_to_message_id"), table_name="chat_messages")
    op.drop_column("chat_messages", "reply_to_message_id")
    op.drop_column("chat_messages", "review_reason")
    op.drop_column("chat_messages", "review_status")
    op.drop_constraint("chat_citations_chunk_id_fkey", "chat_citations", type_="foreignkey")
    op.create_foreign_key(
        op.f("chat_citations_chunk_id_fkey"),
        "chat_citations",
        "legal_chunks",
        ["chunk_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_index(op.f("ix_chat_citations_chunk_id"), table_name="chat_citations")
    op.drop_index("ix_ai_jobs_type_created", table_name="ai_jobs")
    op.drop_index(op.f("ix_tax_alert_citations_chunk_id"), table_name="tax_alert_citations")
    op.drop_index(op.f("ix_tax_alert_citations_alert_id"), table_name="tax_alert_citations")
    op.drop_table("tax_alert_citations")
    op.drop_index(op.f("ix_forecast_points_forecast_id"), table_name="forecast_points")
    op.drop_table("forecast_points")
    op.drop_index(op.f("ix_chat_reviews_message_id"), table_name="chat_reviews")
    op.drop_table("chat_reviews")
    op.drop_index(op.f("ix_legal_document_versions_document_id"), table_name="legal_document_versions")
    op.drop_table("legal_document_versions")
    op.drop_table("ai_settings")
