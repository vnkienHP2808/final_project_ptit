"""Align AI tables with the Spring Boot ERD (separate `erp` database).

- User references become BIGINT like `users.id`. Numeric strings are kept, anything else
  (e.g. dev tokens such as "dev" or "ke-toan-1") becomes NULL.
- Chat: session title, user feedback on answers (`is_correct`, `feedback_note`).
- `tax_rules.category_id` references `categories.id`.
- Forecasting works per `product_variants.id`; money columns are exact NUMERIC(15,2).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

USER_COLUMNS = [
    ("chat_sessions", "user_id"),
    ("chat_messages", "reviewed_by"),
    ("alert_feedback", "user_id"),
    ("tax_rules", "created_by"),
    ("legal_documents", "uploaded_by"),
]


def upgrade() -> None:
    for table, column in USER_COLUMNS:
        op.alter_column(
            table,
            column,
            type_=sa.BigInteger(),
            existing_type=sa.String(length=100),
            existing_nullable=True,
            postgresql_using=f"CASE WHEN {column} ~ '^[0-9]{{1,18}}$' THEN {column}::bigint END",
        )

    op.add_column("chat_sessions", sa.Column("title", sa.String(length=255), nullable=True))
    op.add_column("chat_messages", sa.Column("is_correct", sa.Boolean(), nullable=True))
    op.add_column("chat_messages", sa.Column("feedback_note", sa.Text(), nullable=True))

    op.add_column("tax_rules", sa.Column("category_id", sa.BigInteger(), nullable=True))
    op.create_index(op.f("ix_tax_rules_category_id"), "tax_rules", ["category_id"], unique=False)

    for table in ("forecasts", "restock_suggestions", "pricing_suggestions"):
        op.add_column(table, sa.Column("variant_id", sa.BigInteger(), nullable=True))
        op.create_index(op.f(f"ix_{table}_variant_id"), table, ["variant_id"], unique=False)
    op.add_column("restock_suggestions", sa.Column("supplier_id", sa.BigInteger(), nullable=True))
    op.add_column("restock_suggestions", sa.Column("purchase_order_id", sa.BigInteger(), nullable=True))

    op.alter_column(
        "pricing_suggestions",
        "suggested_price",
        type_=sa.Numeric(15, 2),
        existing_type=sa.Float(),
        existing_nullable=True,
        postgresql_using="suggested_price::numeric(15,2)",
    )
    op.add_column("pricing_suggestions", sa.Column("current_price", sa.Numeric(15, 2), nullable=True))
    op.add_column("pricing_suggestions", sa.Column("applied_by", sa.BigInteger(), nullable=True))
    op.add_column("pricing_suggestions", sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("pricing_suggestions", "applied_at")
    op.drop_column("pricing_suggestions", "applied_by")
    op.drop_column("pricing_suggestions", "current_price")
    op.alter_column(
        "pricing_suggestions",
        "suggested_price",
        type_=sa.Float(),
        existing_type=sa.Numeric(15, 2),
        existing_nullable=True,
        postgresql_using="suggested_price::double precision",
    )

    op.drop_column("restock_suggestions", "purchase_order_id")
    op.drop_column("restock_suggestions", "supplier_id")
    for table in ("forecasts", "restock_suggestions", "pricing_suggestions"):
        op.drop_index(op.f(f"ix_{table}_variant_id"), table_name=table)
        op.drop_column(table, "variant_id")

    op.drop_index(op.f("ix_tax_rules_category_id"), table_name="tax_rules")
    op.drop_column("tax_rules", "category_id")

    op.drop_column("chat_messages", "feedback_note")
    op.drop_column("chat_messages", "is_correct")
    op.drop_column("chat_sessions", "title")

    for table, column in USER_COLUMNS:
        op.alter_column(
            table,
            column,
            type_=sa.String(length=100),
            existing_type=sa.BigInteger(),
            existing_nullable=True,
            postgresql_using=f"{column}::text",
        )
