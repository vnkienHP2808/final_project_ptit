"""Tables owned by the AI Service (see spec Phụ lục A.2).

Business tables (products, tax_categories, invoices, ...) are owned by Spring Boot and
are only read through app.infrastructure.erp.reader.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

EMBEDDING_DIM = 1024


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------------- legal corpus


class LegalDocument(Base):
    __tablename__ = "legal_documents"
    __table_args__ = (
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_documents_dates",
        ),
        CheckConstraint("chunk_count >= 0", name="ck_legal_documents_chunk_count"),
        CheckConstraint("source_type IN ('legal', 'user_guide')", name="ck_legal_documents_source"),
        CheckConstraint(
            "status IN ('pending', 'in_review', 'active', 'superseded', 'expired', 'failed', 'rejected', 'withdrawn')",
            name="ck_legal_documents_status",
        ),
        # The published version whose chunks are active. Paired with id so a document can never point at another
        # document's version; NULL until the first publish (MATCH SIMPLE skips the check).
        ForeignKeyConstraint(
            ["active_version_id", "id"],
            ["legal_document_versions.id", "legal_document_versions.document_id"],
            name="fk_legal_documents_active_version",
            use_alter=True,
        ),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    document_number: Mapped[str] = mapped_column(String(100), index=True)
    title: Mapped[str] = mapped_column(Text)
    document_type: Mapped[str] = mapped_column(String(50))  # luat, nghi_dinh, thong_tu, cong_van, user_guide
    issuer: Mapped[str | None] = mapped_column(String(255))
    issued_date: Mapped[date | None] = mapped_column(Date)
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", index=True
    )  # pending, in_review, active, superseded, expired, failed, rejected, withdrawn
    source_type: Mapped[str] = mapped_column(String(30), default="legal")  # legal | user_guide
    minio_key: Mapped[str] = mapped_column(String(512))
    tax_types: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    active_version_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class LegalDocumentVersion(Base):
    """Immutable source snapshot; re-ingestion never destroys cited chunks."""

    __tablename__ = "legal_document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_no", name="uq_legal_versions_number"),
        UniqueConstraint("id", "document_id", name="uq_legal_versions_id_document"),
        CheckConstraint("version_no > 0", name="ck_legal_versions_number"),
        CheckConstraint(
            "review_status IN ('ingesting', 'in_review', 'published', 'rejected', 'failed')",
            name="ck_legal_versions_review_status",
        ),
        # Spec 4.2: at most one draft per document.
        Index(
            "uq_legal_versions_one_pending",
            "document_id",
            unique=True,
            postgresql_where=text("review_status IN ('ingesting', 'in_review')"),
        ),
        # One live copy of a file: refuses the same upload twice even under concurrency (rejected/failed may retry).
        Index(
            "uq_legal_versions_file_hash",
            "file_hash",
            unique=True,
            postgresql_where=text("file_hash IS NOT NULL AND review_status NOT IN ('rejected', 'failed')"),
        ),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="RESTRICT"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str | None] = mapped_column(String(64))  # NULL for migrated legacy versions
    minio_key: Mapped[str] = mapped_column(String(512))
    metadata_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))
    review_status: Mapped[str] = mapped_column(String(20), default="published", server_default="published")
    pending_relations: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    ingest_report: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    # preamble and Chương/Mục headings for the reading view (ingestion/domain/outline.py); {} before migration 0013
    outline: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    file_hash: Mapped[str | None] = mapped_column(String(64))  # SHA-256 of the uploaded file
    uploaded_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[int | None] = mapped_column(BigInteger)


class LegalDocumentRelation(Base):
    __tablename__ = "legal_document_relations"
    __table_args__ = (
        CheckConstraint("document_id <> related_document_id", name="ck_legal_relations_not_self"),
        CheckConstraint("relation_type IN ('replaces', 'amends', 'repeals')", name="ck_legal_relations_type"),
        UniqueConstraint("document_id", "related_document_id", "relation_type", name="uq_legal_relations"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    related_document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    relation_type: Mapped[str] = mapped_column(String(20))  # replaces, amends, repeals
    note: Mapped[str | None] = mapped_column(Text)
    effective_from: Mapped[date | None] = mapped_column(Date)
    affected_paths: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))


class LegalChunk(Base):
    __tablename__ = "legal_chunks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    document_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("legal_document_versions.id", ondelete="RESTRICT"), index=True
    )
    parent_chunk_id: Mapped[str | None] = mapped_column(ForeignKey("legal_chunks.id", ondelete="SET NULL"), index=True)
    structure_path: Mapped[str] = mapped_column(String(512))
    level: Mapped[str] = mapped_column(String(20), default="khoan")  # dieu | khoan | bieu_mau (form)
    order_no: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text)
    token_count: Mapped[int] = mapped_column(Integer)
    tax_types: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    # Model that produced `embedding`; vectors of different models live in different spaces and are never mixed.
    embedding_model: Mapped[str | None] = mapped_column(String(200), index=True)
    content_tsv = mapped_column(TSVECTOR, Computed("to_tsvector('simple', content)", persisted=True))
    # staged | active | superseded | archived
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)

    __table_args__ = (
        UniqueConstraint("id", "document_id", name="uq_legal_chunks_id_document"),
        ForeignKeyConstraint(
            ["document_version_id", "document_id"],
            ["legal_document_versions.id", "legal_document_versions.document_id"],
            name="fk_legal_chunks_version_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["parent_chunk_id", "document_id"],
            ["legal_chunks.id", "legal_chunks.document_id"],
            name="fk_legal_chunks_parent_document",
        ),
        CheckConstraint("token_count >= 0 AND order_no >= 0", name="ck_legal_chunks_counts"),
        CheckConstraint("parent_chunk_id IS NULL OR parent_chunk_id <> id", name="ck_legal_chunks_not_self"),
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_chunks_dates",
        ),
        CheckConstraint("status IN ('staged', 'active', 'superseded', 'archived')", name="ck_legal_chunks_status"),
        Index(
            "ix_legal_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_legal_chunks_content_tsv_gin", "content_tsv", postgresql_using="gin"),
        Index("ix_legal_chunks_document_status", "document_id", "status"),
    )


class LegalAdminAudit(Base):
    """Append-only log of every reviewer write on the legal corpus (spec 4.3).

    document_id/version_id are logical references, not foreign keys: the history must survive deleting a draft.
    """

    __tablename__ = "legal_admin_audit"
    __table_args__ = (
        CheckConstraint(
            "action IN ('upload', 'upload_version', 'update_metadata', 'update_relations', 'publish', 'reject',"
            " 'restore_version', 'withdraw', 'reinstate', 'delete_draft')",
            name="ck_legal_admin_audit_action",
        ),
        Index("ix_legal_admin_audit_document_created", "document_id", "created_at"),
        Index("ix_legal_admin_audit_actor_created", "actor_id", "created_at"),
        Index("ix_legal_admin_audit_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    actor_id: Mapped[int] = mapped_column(BigInteger)  # users.id from the JWT sub
    actor_roles: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    action: Mapped[str] = mapped_column(String(30))
    document_id: Mapped[str] = mapped_column(UUID(as_uuid=False))
    version_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False))
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CalculatorRule(Base):
    """One versioned calculator parameter with its verbatim legal basis (calculator spec 4.1)."""

    __tablename__ = "calculator_rules"
    __table_args__ = (
        ForeignKeyConstraint(
            ["verified_version_id", "legal_document_id"],
            ["legal_document_versions.id", "legal_document_versions.document_id"],
            name="fk_calculator_rules_version_document",
            ondelete="RESTRICT",
        ),
        CheckConstraint("tax_type IN ('CIT')", name="ck_calculator_rules_tax_type"),
        CheckConstraint("unit IN ('rate', 'vnd', 'none')", name="ck_calculator_rules_unit"),
        CheckConstraint(
            "status IN ('active', 'needs_reverification', 'retired')", name="ck_calculator_rules_status"
        ),
        CheckConstraint("period_to IS NULL OR period_to >= period_from", name="ck_calculator_rules_period"),
        Index("ix_calculator_rules_type_status_period", "tax_type", "status", "period_from"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    tax_type: Mapped[str] = mapped_column(String(20), default="CIT")
    rule_key: Mapped[str] = mapped_column(String(80))
    value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6))
    unit: Mapped[str] = mapped_column(String(10))
    conditions: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    period_from: Mapped[int] = mapped_column(Integer)
    period_to: Mapped[int | None] = mapped_column(Integer)
    legal_document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="RESTRICT"), index=True)
    verified_version_id: Mapped[str] = mapped_column(UUID(as_uuid=False))
    verified_relation_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    structure_path: Mapped[str] = mapped_column(String(512))
    chunk_id: Mapped[str] = mapped_column(ForeignKey("legal_chunks.id", ondelete="RESTRICT"))
    source_quote: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="active")
    review_reason: Mapped[str | None] = mapped_column(Text)
    verified_by: Mapped[int | None] = mapped_column(BigInteger)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=text("now()")
    )


class CalculatorRuleAudit(Base):
    """Append-only log of reviewer writes on calculator rules (calculator spec 4.2)."""

    __tablename__ = "calculator_rule_audit"
    __table_args__ = (
        CheckConstraint("action IN ('create', 'confirm', 'retire', 'flag')", name="ck_calculator_rule_audit_action"),
        Index("ix_calculator_rule_audit_rule_created", "rule_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    actor_id: Mapped[int] = mapped_column(BigInteger)
    actor_roles: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    action: Mapped[str] = mapped_column(String(20))
    rule_id: Mapped[str] = mapped_column(UUID(as_uuid=False))  # logical reference: history outlives nothing else
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))


# --------------------------------------------------------------------------- tax rules & alerts


class TaxRule(Base):
    __tablename__ = "tax_rules"
    __table_args__ = (
        ForeignKeyConstraint(
            ["legal_version_id", "legal_document_id"],
            ["legal_document_versions.id", "legal_document_versions.document_id"],
            name="fk_tax_rules_version_document",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "legal_version_id IS NULL OR legal_document_id IS NOT NULL", name="ck_tax_rules_version_document"
        ),
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from", name="ck_tax_rules_dates"
        ),
        CheckConstraint("priority >= 0", name="ck_tax_rules_priority"),
        CheckConstraint("rule_type IN ('value_domain', 'category_mapping', 'confirmed')", name="ck_tax_rules_type"),
        Index("ix_tax_rules_active_dates", "is_active", "effective_from", "effective_to"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    rule_type: Mapped[str] = mapped_column(String(30), index=True)  # value_domain, category_mapping, confirmed
    category_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # Spring Boot categories.id
    category_pattern: Mapped[str | None] = mapped_column(String(255))  # keyword rules on product names
    product_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    allowed_rates: Mapped[list[float] | None] = mapped_column(ARRAY(Float))
    legal_document_id: Mapped[str | None] = mapped_column(
        ForeignKey("legal_documents.id", ondelete="SET NULL"), index=True
    )
    structure_path: Mapped[str | None] = mapped_column(String(512))
    legal_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("legal_document_versions.id", ondelete="RESTRICT"), index=True
    )
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    conditions: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    note: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class TaxAlert(Base):
    __tablename__ = "tax_alerts"
    __table_args__ = (
        Index("ix_tax_alerts_product_status", "product_id", "status"),
        Index(
            "uq_tax_alerts_open_fingerprint",
            "product_id",
            "input_fingerprint",
            unique=True,
            postgresql_where=text("status = 'open' AND input_fingerprint IS NOT NULL"),
        ),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_tax_alerts_confidence"),
        CheckConstraint(
            "status IN ('open', 'confirmed', 'dismissed', 'overridden', 'stale')", name="ck_tax_alerts_status"
        ),
        CheckConstraint("suggested_rate IS NULL OR suggested_rate >= 0", name="ck_tax_alerts_rate"),
        CheckConstraint("severity IN ('high', 'medium', 'low')", name="ck_tax_alerts_severity"),
        CheckConstraint("source IN ('rule', 'llm')", name="ck_tax_alerts_source"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger)
    current_tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    suggested_tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    suggested_rate: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    current_rate: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    product_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    input_fingerprint: Mapped[str | None] = mapped_column(String(64))
    input_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    severity: Mapped[str] = mapped_column(String(20))  # high, medium, low
    confidence: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(20))  # rule | llm
    legal_basis: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    reasoning: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default="open", index=True
    )  # open, confirmed, dismissed, overridden
    job_id: Mapped[str | None] = mapped_column(ForeignKey("ai_jobs.id", ondelete="SET NULL"), index=True)
    first_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlertFeedback(Base):
    __tablename__ = "alert_feedback"
    __table_args__ = (
        CheckConstraint("action IN ('confirm', 'dismiss', 'override')", name="ck_alert_feedback_action"),
        CheckConstraint(
            "action <> 'dismiss' OR NULLIF(btrim(reason), '') IS NOT NULL", name="ck_alert_feedback_dismiss_reason"
        ),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    alert_id: Mapped[str] = mapped_column(ForeignKey("tax_alerts.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(20))  # confirm, dismiss, override
    chosen_tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    reason: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TaxAlertCitation(Base):
    __tablename__ = "tax_alert_citations"
    __table_args__ = (UniqueConstraint("alert_id", "chunk_id", name="uq_tax_alert_citations"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    alert_id: Mapped[str] = mapped_column(ForeignKey("tax_alerts.id", ondelete="CASCADE"), index=True)
    chunk_id: Mapped[str] = mapped_column(ForeignKey("legal_chunks.id", ondelete="RESTRICT"), index=True)
    quote: Mapped[str] = mapped_column(Text)


# --------------------------------------------------------------------------- chat


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'pending_expert', 'closed')", name="ck_chat_sessions_status"),
    )

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # Spring Boot users.id
    title: Mapped[str | None] = mapped_column(String(255))  # from the first question
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)  # active, pending_expert, closed
    company_context: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # one question at a time


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant', 'expert')", name="ck_chat_messages_role"),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="ck_chat_messages_confidence"
        ),
        CheckConstraint(
            "review_status IN ('unreviewed', 'pending', 'approved', 'rejected')", name="ck_chat_messages_review_status"
        ),
        CheckConstraint("reply_to_message_id IS NULL OR reply_to_message_id <> id", name="ck_chat_messages_not_self"),
        Index("ix_chat_messages_session_created", "session_id", "created_at"),
        Index("ix_chat_messages_review_queue", "review_status", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # user | assistant | expert
    content: Mapped[str] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(50))
    conversation_state: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    confidence: Mapped[float | None] = mapped_column(Float)
    needs_expert: Mapped[bool] = mapped_column(Boolean, default=False)
    clarification: Mapped[str | None] = mapped_column(Text)
    caveats: Mapped[list[str]] = mapped_column(JSONB, default=list)
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trace_id: Mapped[str | None] = mapped_column(String(64), index=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)  # user feedback: Hữu ích / Chưa đúng
    feedback_note: Mapped[str | None] = mapped_column(Text)
    review_status: Mapped[str] = mapped_column(String(20), default="unreviewed", server_default="unreviewed")
    review_reason: Mapped[str | None] = mapped_column(Text)
    reply_to_message_id: Mapped[str | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"), index=True
    )
    # memory v2 (0012): embedding of a user question, to search the user's past conversations
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChatIdempotencyKey(Base):
    """One POST /ai/chat submission per (principal, Idempotency-Key), kept for CHAT_IDEMPOTENCY_TTL_HOURS."""

    __tablename__ = "chat_idempotency_keys"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'done')", name="ck_chat_idempotency_keys_status"),
        Index("ix_chat_idempotency_keys_expires", "expires_at"),
    )

    principal: Mapped[str] = mapped_column(String(100), primary_key=True)  # JWT sub
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="running")
    message_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False))
    response: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ChatCitation(Base):
    __tablename__ = "chat_citations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    message_id: Mapped[str] = mapped_column(ForeignKey("chat_messages.id", ondelete="CASCADE"), index=True)
    chunk_id: Mapped[str | None] = mapped_column(ForeignKey("legal_chunks.id", ondelete="RESTRICT"), index=True)
    document_number: Mapped[str | None] = mapped_column(String(100))
    structure_path: Mapped[str | None] = mapped_column(String(512))
    quote: Mapped[str] = mapped_column(Text)
    label: Mapped[str | None] = mapped_column(String(10))  # [C1]..[Cn] marker used in the answer text
    order_no: Mapped[int] = mapped_column(Integer, default=0)


class ChatReview(Base):
    """Append-only review history, separate from the latest message review state."""

    __tablename__ = "chat_reviews"
    __table_args__ = (
        CheckConstraint("decision IN ('approved', 'rejected')", name="ck_chat_reviews_decision"),
        CheckConstraint(
            "decision <> 'rejected' OR NULLIF(btrim(reason), '') IS NOT NULL", name="ck_chat_reviews_reject_reason"
        ),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    message_id: Mapped[str] = mapped_column(ForeignKey("chat_messages.id", ondelete="CASCADE"), index=True)
    corrected_message_id: Mapped[str | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"), index=True
    )
    reviewer_id: Mapped[int] = mapped_column(BigInteger)
    decision: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))


# --------------------------------------------------------------------------- jobs & traces


class AIJob(Base):
    __tablename__ = "ai_jobs"
    __table_args__ = (
        CheckConstraint("progress >= 0 AND progress <= 100", name="ck_ai_jobs_progress"),
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'partial_failed', 'failed')", name="ck_ai_jobs_status"
        ),
        Index("ix_ai_jobs_type_created", "job_type", "created_at"),
        Index("ix_ai_jobs_status_updated", "status", "updated_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    job_type: Mapped[str] = mapped_column(String(50), index=True)
    scope: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(
        String(20), default="queued", index=True
    )  # queued, running, done, partial_failed, failed
    progress: Mapped[int] = mapped_column(Integer, default=0)
    result_summary: Mapped[dict] = mapped_column(JSONB, default=dict)
    errors: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    trace_id: Mapped[str] = mapped_column(String(64), default=new_id, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(BigInteger, index=True)  # users.id; NULL for service principals
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=func.now()
    )


class AITrace(Base):
    __tablename__ = "ai_traces"
    __table_args__ = (
        CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0 AND estimated_cost >= 0 AND duration_ms >= 0",
            name="ck_ai_traces_metrics",
        ),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    trace_id: Mapped[str] = mapped_column(String(64), index=True)
    flow: Mapped[str | None] = mapped_column(String(30), index=True)  # tax_qa, ingestion, tax_alert
    job_id: Mapped[str | None] = mapped_column(ForeignKey("ai_jobs.id", ondelete="SET NULL"), index=True)
    session_id: Mapped[str | None] = mapped_column(String(100), index=True)
    node_name: Mapped[str] = mapped_column(String(100))
    model_name: Mapped[str | None] = mapped_column(String(100))
    prompt_version: Mapped[str | None] = mapped_column(String(50))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    used_fallback: Mapped[bool] = mapped_column(Boolean, default=False)
    input_excerpt: Mapped[str | None] = mapped_column(Text)
    output_excerpt: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


# --------------------------------------------------------------------------- forecasting


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint("job_id", "variant_id", "horizon_days", name="uq_forecasts_job_variant_horizon"),
        CheckConstraint("horizon_days > 0", name="ck_forecasts_horizon"),
        CheckConstraint(
            "lower_bound >= 0 AND forecast_qty >= lower_bound AND upper_bound >= forecast_qty",
            name="ck_forecasts_bounds",
        ),
        CheckConstraint("mape IS NULL OR mape >= 0", name="ck_forecasts_mape"),
        Index("ix_forecasts_variant_run", "variant_id", "run_date"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger, index=True)
    variant_id: Mapped[int] = mapped_column(BigInteger, index=True)  # Spring Boot product_variants.id
    job_id: Mapped[str | None] = mapped_column(ForeignKey("ai_jobs.id", ondelete="RESTRICT"), index=True)
    input_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    run_date: Mapped[date] = mapped_column(Date, index=True)
    data_profile: Mapped[str] = mapped_column(String(20))  # full | sparse | new
    method: Mapped[str] = mapped_column(String(30))
    horizon_days: Mapped[int] = mapped_column(Integer)
    forecast_qty: Mapped[float] = mapped_column(Float)
    lower_bound: Mapped[float] = mapped_column(Float)
    upper_bound: Mapped[float] = mapped_column(Float)
    mape: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RestockSuggestion(Base):
    __tablename__ = "restock_suggestions"
    __table_args__ = (
        UniqueConstraint("job_id", "variant_id", name="uq_restock_job_variant"),
        CheckConstraint("suggested_qty > 0 AND reorder_point >= 0", name="ck_restock_quantities"),
        CheckConstraint("status IN ('open', 'ordered', 'dismissed', 'stale')", name="ck_restock_status"),
        Index("ix_restock_variant_run", "variant_id", "run_date"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger, index=True)
    variant_id: Mapped[int] = mapped_column(BigInteger, index=True)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("ai_jobs.id", ondelete="RESTRICT"), index=True)
    forecast_id: Mapped[str | None] = mapped_column(ForeignKey("forecasts.id", ondelete="RESTRICT"), index=True)
    input_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    handled_by: Mapped[int | None] = mapped_column(BigInteger)
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    feedback_note: Mapped[str | None] = mapped_column(Text)
    supplier_id: Mapped[int | None] = mapped_column(BigInteger)  # supplier of the latest completed purchase
    purchase_order_id: Mapped[int | None] = mapped_column(BigInteger)  # draft purchase order created from it
    run_date: Mapped[date] = mapped_column(Date, index=True)
    current_stock: Mapped[float] = mapped_column(Float)
    reorder_point: Mapped[float] = mapped_column(Float)
    suggested_qty: Mapped[float] = mapped_column(Float)
    days_until_stockout: Mapped[float | None] = mapped_column(Float)
    priority: Mapped[str] = mapped_column(String(20))
    explanation: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PricingSuggestion(Base):
    __tablename__ = "pricing_suggestions"
    __table_args__ = (
        UniqueConstraint("job_id", "variant_id", "reason_code", name="uq_pricing_job_variant_reason"),
        CheckConstraint(
            "(current_price IS NULL OR current_price >= 0) AND (suggested_price IS NULL OR suggested_price >= 0)",
            name="ck_pricing_prices",
        ),
        CheckConstraint("status IN ('open', 'applied', 'dismissed', 'seen', 'stale')", name="ck_pricing_status"),
        Index("ix_pricing_variant_run", "variant_id", "run_date"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger, index=True)
    variant_id: Mapped[int] = mapped_column(BigInteger, index=True)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("ai_jobs.id", ondelete="RESTRICT"), index=True)
    forecast_id: Mapped[str | None] = mapped_column(ForeignKey("forecasts.id", ondelete="RESTRICT"), index=True)
    input_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    feedback_note: Mapped[str | None] = mapped_column(Text)
    run_date: Mapped[date] = mapped_column(Date, index=True)
    reason_code: Mapped[str] = mapped_column(String(50))
    days_of_inventory: Mapped[float | None] = mapped_column(Float)
    suggested_action: Mapped[str] = mapped_column(String(100))
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    suggested_price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    explanation: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    applied_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ForecastPoint(Base):
    __tablename__ = "forecast_points"
    __table_args__ = (
        UniqueConstraint("forecast_id", "forecast_date", name="uq_forecast_points_date"),
        CheckConstraint(
            "lower_bound >= 0 AND predicted_qty >= lower_bound AND upper_bound >= predicted_qty",
            name="ck_forecast_points_bounds",
        ),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    forecast_id: Mapped[str] = mapped_column(ForeignKey("forecasts.id", ondelete="CASCADE"), index=True)
    forecast_date: Mapped[date] = mapped_column(Date)
    predicted_qty: Mapped[float] = mapped_column(Float)
    lower_bound: Mapped[float] = mapped_column(Float)
    upper_bound: Mapped[float] = mapped_column(Float)


class AISetting(Base):
    __tablename__ = "ai_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB)
    description: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[int | None] = mapped_column(BigInteger)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=text("now()")
    )


class UserMemory(Base):
    """What the assistant remembers about one account across conversations (research 2026-11-17 §4.2): how the user
    wants to be addressed, stable preferences and facts, and corrections; each with the user's own words."""

    __tablename__ = "user_memories"
    __table_args__ = (
        CheckConstraint("kind IN ('address', 'preference', 'fact', 'correction', 'habit')",
                        name="ck_user_memories_kind"),
        CheckConstraint("status IN ('active', 'superseded')", name="ck_user_memories_status"),
        CheckConstraint("char_length(content) BETWEEN 1 AND 500", name="ck_user_memories_content"),
        Index("ix_user_memories_user_status_kind", "user_id", "status", "kind"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    user_id: Mapped[int] = mapped_column(BigInteger)  # ERP users.id (logical reference, no cross-DB FK)
    kind: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    value: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    quote: Mapped[str | None] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(40))  # memory page topic; null means the kind's default topic
    # habits (0012): the user questions that prove it, how many and in how many conversations
    evidence: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    source_message_id: Mapped[str | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"), index=True)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    status: Mapped[str] = mapped_column(String(20), default="active", server_default="active")
    superseded_by: Mapped[str | None] = mapped_column(ForeignKey("user_memories.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserMemorySetting(Base):
    """Memory is on by default; a user may turn it off (research 2026-11-17 §4.4, decided 17/11)."""

    __tablename__ = "user_memory_settings"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=func.now())


class AnswerCase(Base):
    """An answer an expert corrected: every account's similar questions are guided by it (system-wide learning only
    through expert review, research 2026-11-17 §4.3)."""

    __tablename__ = "answer_cases"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'retired')", name="ck_answer_cases_status"),
        Index("ix_answer_cases_status", "status"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    message_id: Mapped[str | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"), index=True, unique=True)
    question: Mapped[str] = mapped_column(Text)
    wrong_answer: Mapped[str] = mapped_column(Text)
    corrected_answer: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    status: Mapped[str] = mapped_column(String(20), default="active", server_default="active")
    created_by: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class CorpusSuggestion(Base):
    """A document the web named and the corpus lacks, for TAX_REVIEWER to add (spec 2026-11-20-web-search §4.5).
    Never holds the question, the company or who asked: only what identifies the document."""

    __tablename__ = "corpus_suggestions"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'dismissed', 'ingested')", name="ck_corpus_suggestions_status"),
        CheckConstraint("kind IN ('official', 'secondary')", name="ck_corpus_suggestions_kind"),
        CheckConstraint("seen_count >= 1", name="ck_corpus_suggestions_seen_count"),
        Index("uq_corpus_suggestions_open_number", "document_number", unique=True,
              postgresql_where=text("status = 'open'")),
        Index("ix_corpus_suggestions_status_seen", "status", "seen_count"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    document_number: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    domain: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(20))
    seen_count: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    status: Mapped[str] = mapped_column(String(20), default="open", server_default="open")
    handled_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(Text)


class AgentAction(Base):
    """An ERP change the tax agent proposed; Java applies it when the asker confirms (spec
    2026-11-21-agent-confirmed-actions §3.4). AI reads the ERP only."""

    __tablename__ = "agent_actions"
    __table_args__ = (
        CheckConstraint("kind IN ('set_product_tax_category', 'update_company_tax_profile')",
                        name="ck_agent_actions_kind"),
        CheckConstraint("status IN ('proposed', 'expired', 'dismissed', 'superseded', 'claimed', 'applied', 'stale', "
                        "'failed', 'undo_claimed', 'undone')", name="ck_agent_actions_status"),
        CheckConstraint("outcome IS NULL OR outcome IN ('applied', 'stale', 'failed', 'undone', 'undo_stale', "
                        "'undo_failed')", name="ck_agent_actions_outcome"),
        Index("ix_agent_actions_session", "session_id", "turn_id"),
        Index("ix_agent_actions_message", "message_id"),
        Index("ix_agent_actions_user_status", "user_id", "status"),
        Index("uq_agent_actions_open_target", "session_id", "kind", "target_key", unique=True,
              postgresql_where=text("status = 'proposed'")),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"))
    turn_id: Mapped[str] = mapped_column(UUID(as_uuid=False))
    message_id: Mapped[str | None] = mapped_column(ForeignKey("chat_messages.id", ondelete="SET NULL"))
    user_id: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    label: Mapped[str] = mapped_column(String(8))
    kind: Mapped[str] = mapped_column(String(40))
    target_key: Mapped[str] = mapped_column(String(60))
    target: Mapped[dict] = mapped_column(JSONB)
    before: Mapped[dict] = mapped_column(JSONB)
    after: Mapped[dict] = mapped_column(JSONB)
    evidence: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    status: Mapped[str] = mapped_column(String(20), default="proposed", server_default="proposed")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    claim_token: Mapped[str | None] = mapped_column(UUID(as_uuid=False))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claimed_by: Mapped[int | None] = mapped_column(BigInteger)
    outcome: Mapped[str | None] = mapped_column(String(20))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undo_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result_detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
