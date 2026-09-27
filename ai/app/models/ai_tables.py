"""Tables owned by the AI Service (see spec Phụ lục A.2).

Business tables (products, tax_categories, invoices, ...) are owned by Spring Boot and
are only read through app.tools.erp_data.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    Computed,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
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
    )  # pending, active, superseded, expired, failed
    source_type: Mapped[str] = mapped_column(String(30), default="legal")  # legal | user_guide
    minio_key: Mapped[str] = mapped_column(String(512))
    tax_types: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class LegalDocumentRelation(Base):
    __tablename__ = "legal_document_relations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    related_document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    relation_type: Mapped[str] = mapped_column(String(20))  # replaces, amends, repeals
    note: Mapped[str | None] = mapped_column(Text)


class LegalChunk(Base):
    __tablename__ = "legal_chunks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    parent_chunk_id: Mapped[str | None] = mapped_column(ForeignKey("legal_chunks.id", ondelete="SET NULL"))
    structure_path: Mapped[str] = mapped_column(String(512))
    level: Mapped[str] = mapped_column(String(20), default="khoan")  # dieu (parent) | khoan (child)
    order_no: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text)
    token_count: Mapped[int] = mapped_column(Integer)
    tax_types: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    # Model that produced `embedding`; vectors of different models live in different spaces and are never mixed.
    embedding_model: Mapped[str | None] = mapped_column(String(200), index=True)
    content_tsv = mapped_column(TSVECTOR, Computed("to_tsvector('simple', content)", persisted=True))
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)  # active | superseded
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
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


# --------------------------------------------------------------------------- tax rules & alerts


class TaxRule(Base):
    __tablename__ = "tax_rules"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    rule_type: Mapped[str] = mapped_column(String(30), index=True)  # value_domain, category_mapping, confirmed
    category_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # Spring Boot categories.id
    category_pattern: Mapped[str | None] = mapped_column(String(255))  # keyword rules on product names
    product_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    allowed_rates: Mapped[list[float] | None] = mapped_column(ARRAY(Float))
    legal_document_id: Mapped[str | None] = mapped_column(ForeignKey("legal_documents.id", ondelete="SET NULL"))
    structure_path: Mapped[str | None] = mapped_column(String(512))
    priority: Mapped[int] = mapped_column(Integer, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class TaxAlert(Base):
    __tablename__ = "tax_alerts"
    __table_args__ = (Index("ix_tax_alerts_product_status", "product_id", "status"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger)
    current_tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    suggested_tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    suggested_rate: Mapped[float | None] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(20))  # high, medium, low
    confidence: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(20))  # rule | llm
    legal_basis: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    reasoning: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default="open", index=True
    )  # open, confirmed, dismissed, overridden
    job_id: Mapped[str | None] = mapped_column(ForeignKey("ai_jobs.id", ondelete="SET NULL"))
    first_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlertFeedback(Base):
    __tablename__ = "alert_feedback"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    alert_id: Mapped[str] = mapped_column(ForeignKey("tax_alerts.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(20))  # confirm, dismiss, override
    chosen_tax_category_id: Mapped[int | None] = mapped_column(BigInteger)
    reason: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# --------------------------------------------------------------------------- chat


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # Spring Boot users.id
    title: Mapped[str | None] = mapped_column(String(255))  # from the first question
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)  # active, pending_expert, closed
    company_context: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # user | assistant | expert
    content: Mapped[str] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(50))
    confidence: Mapped[float | None] = mapped_column(Float)
    needs_expert: Mapped[bool] = mapped_column(Boolean, default=False)
    clarification: Mapped[str | None] = mapped_column(Text)
    caveats: Mapped[list[str]] = mapped_column(JSONB, default=list)
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trace_id: Mapped[str | None] = mapped_column(String(64), index=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)  # user feedback: Hữu ích / Chưa đúng
    feedback_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChatCitation(Base):
    __tablename__ = "chat_citations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    message_id: Mapped[str] = mapped_column(ForeignKey("chat_messages.id", ondelete="CASCADE"), index=True)
    chunk_id: Mapped[str | None] = mapped_column(ForeignKey("legal_chunks.id", ondelete="SET NULL"))
    document_number: Mapped[str | None] = mapped_column(String(100))
    structure_path: Mapped[str | None] = mapped_column(String(512))
    quote: Mapped[str] = mapped_column(Text)
    label: Mapped[str | None] = mapped_column(String(10))  # [C1]..[Cn] marker used in the answer text
    order_no: Mapped[int] = mapped_column(Integer, default=0)


# --------------------------------------------------------------------------- jobs & traces


class AIJob(Base):
    __tablename__ = "ai_jobs"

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


class AITrace(Base):
    __tablename__ = "ai_traces"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    trace_id: Mapped[str] = mapped_column(String(64), index=True)
    flow: Mapped[str | None] = mapped_column(String(30), index=True)  # tax_qa, ingestion, tax_alert, forecast
    job_id: Mapped[str | None] = mapped_column(ForeignKey("ai_jobs.id", ondelete="SET NULL"))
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

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger, index=True)
    variant_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # Spring Boot product_variants.id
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

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger, index=True)
    variant_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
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

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    product_id: Mapped[int] = mapped_column(BigInteger, index=True)
    variant_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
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
