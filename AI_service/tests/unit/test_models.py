from pgvector.sqlalchemy import Vector
from sqlalchemy import BigInteger, Boolean, DateTime, Float, Numeric, String, Text
from sqlalchemy.dialects.postgresql import TSVECTOR

from app.models import Base

EXPECTED_TABLES = {
    "legal_documents",
    "legal_document_relations",
    "legal_chunks",
    "tax_rules",
    "tax_alerts",
    "alert_feedback",
    "chat_sessions",
    "chat_messages",
    "chat_citations",
    "ai_jobs",
    "ai_traces",
    "forecasts",
    "restock_suggestions",
    "pricing_suggestions",
}


def test_all_ai_tables_are_declared() -> None:
    assert EXPECTED_TABLES <= set(Base.metadata.tables)


def test_legal_chunks_has_vector_and_tsvector_columns() -> None:
    table = Base.metadata.tables["legal_chunks"]
    embedding = table.c.embedding
    assert isinstance(embedding.type, Vector)
    assert embedding.type.dim == 1024
    assert isinstance(table.c.content_tsv.type, TSVECTOR)
    assert table.c.content_tsv.computed is not None


def test_legal_chunks_has_hnsw_and_gin_indexes() -> None:
    table = Base.metadata.tables["legal_chunks"]
    by_name = {index.name: index for index in table.indexes}
    hnsw = by_name["ix_legal_chunks_embedding_hnsw"]
    assert hnsw.dialect_options["postgresql"]["using"] == "hnsw"
    assert hnsw.dialect_options["postgresql"]["ops"] == {"embedding": "vector_cosine_ops"}
    gin = by_name["ix_legal_chunks_content_tsv_gin"]
    assert gin.dialect_options["postgresql"]["using"] == "gin"


def test_legal_documents_track_effectivity() -> None:
    cols = set(Base.metadata.tables["legal_documents"].c.keys())
    assert {"effective_from", "effective_to", "issued_date", "status", "source_type"} <= cols


def test_user_references_are_bigint_like_spring_users_id() -> None:
    """ERD users.id is BIGINT; every AI column pointing at a user must use the same type."""
    tables = Base.metadata.tables
    for table, column in [
        ("chat_sessions", "user_id"),
        ("chat_messages", "reviewed_by"),
        ("alert_feedback", "user_id"),
        ("tax_rules", "created_by"),
        ("legal_documents", "uploaded_by"),
        ("pricing_suggestions", "applied_by"),
    ]:
        assert isinstance(tables[table].c[column].type, BigInteger), f"{table}.{column}"


def test_chat_tables_carry_title_and_user_feedback() -> None:
    tables = Base.metadata.tables
    assert isinstance(tables["chat_sessions"].c.title.type, String)
    assert isinstance(tables["chat_messages"].c.is_correct.type, Boolean)
    assert isinstance(tables["chat_messages"].c.feedback_note.type, Text)


def test_tax_rules_reference_categories_by_id() -> None:
    assert isinstance(Base.metadata.tables["tax_rules"].c.category_id.type, BigInteger)


def test_forecasting_tables_work_per_variant() -> None:
    """ERD tracks stock, invoices and purchases per product_variants.id."""
    tables = Base.metadata.tables
    for table in ("forecasts", "restock_suggestions", "pricing_suggestions"):
        assert isinstance(tables[table].c.variant_id.type, BigInteger), table
    restock = tables["restock_suggestions"].c
    assert isinstance(restock.supplier_id.type, BigInteger)
    assert isinstance(restock.purchase_order_id.type, BigInteger)
    assert isinstance(tables["pricing_suggestions"].c.applied_at.type, DateTime)


def test_money_columns_are_exact_decimals() -> None:
    pricing = Base.metadata.tables["pricing_suggestions"].c
    for column in (pricing.suggested_price, pricing.current_price):
        assert isinstance(column.type, Numeric) and not isinstance(column.type, Float)
        assert (column.type.precision, column.type.scale) == (15, 2)


def test_legal_admin_columns_and_audit_table_are_declared() -> None:
    tables = Base.metadata.tables
    assert "legal_admin_audit" in tables
    versions = set(tables["legal_document_versions"].c.keys())
    assert {"review_status", "pending_relations", "ingest_report", "file_hash", "uploaded_by",
            "published_at", "published_by"} <= versions
    assert "active_version_id" in tables["legal_documents"].c
    indexes = {index.name: index for index in tables["legal_document_versions"].indexes}
    pending = indexes["uq_legal_versions_one_pending"]
    assert pending.unique and "ingesting" in str(pending.dialect_options["postgresql"]["where"])
    files = indexes["uq_legal_versions_file_hash"]
    assert files.unique and "rejected" in str(files.dialect_options["postgresql"]["where"])
    for table, column in [("legal_admin_audit", "actor_id"), ("legal_document_versions", "published_by")]:
        assert isinstance(tables[table].c[column].type, BigInteger)
