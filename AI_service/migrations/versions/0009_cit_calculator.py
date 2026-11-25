"""CIT calculator: versioned rule parameters with their verbatim legal basis, and the reviewer audit log.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "calculator_rules",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("tax_type", sa.String(20), nullable=False),
        sa.Column("rule_key", sa.String(80), nullable=False),
        sa.Column("value", sa.Numeric(20, 6), nullable=True),
        sa.Column("unit", sa.String(10), nullable=False),
        sa.Column("conditions", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("period_from", sa.Integer(), nullable=False),
        sa.Column("period_to", sa.Integer(), nullable=True),
        sa.Column("legal_document_id", UUID(as_uuid=False), nullable=False),
        sa.Column("verified_version_id", UUID(as_uuid=False), nullable=False),
        sa.Column("verified_relation_ids", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("structure_path", sa.String(512), nullable=False),
        sa.Column("chunk_id", UUID(as_uuid=False), nullable=False),
        sa.Column("source_quote", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("review_reason", sa.Text(), nullable=True),
        sa.Column("verified_by", sa.BigInteger(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["legal_document_id"], ["legal_documents.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["chunk_id"], ["legal_chunks.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["verified_version_id", "legal_document_id"],
            ["legal_document_versions.id", "legal_document_versions.document_id"],
            name="fk_calculator_rules_version_document",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("tax_type IN ('CIT')", name="ck_calculator_rules_tax_type"),
        sa.CheckConstraint("unit IN ('rate', 'vnd', 'none')", name="ck_calculator_rules_unit"),
        sa.CheckConstraint(
            "status IN ('active', 'needs_reverification', 'retired')", name="ck_calculator_rules_status"
        ),
        sa.CheckConstraint("period_to IS NULL OR period_to >= period_from", name="ck_calculator_rules_period"),
    )
    op.create_index(op.f("ix_calculator_rules_legal_document_id"), "calculator_rules", ["legal_document_id"])
    op.create_index(
        "ix_calculator_rules_type_status_period", "calculator_rules", ["tax_type", "status", "period_from"]
    )

    op.create_table(
        "calculator_rule_audit",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_roles", ARRAY(sa.Text()), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("rule_id", UUID(as_uuid=False), nullable=False),
        sa.Column("before", JSONB(), nullable=True),
        sa.Column("after", JSONB(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("action IN ('create', 'confirm', 'retire', 'flag')", name="ck_calculator_rule_audit_action"),
    )
    op.create_index("ix_calculator_rule_audit_rule_created", "calculator_rule_audit", ["rule_id", "created_at"])


def downgrade():
    op.drop_index("ix_calculator_rule_audit_rule_created", table_name="calculator_rule_audit")
    op.drop_table("calculator_rule_audit")
    op.drop_index("ix_calculator_rules_type_status_period", table_name="calculator_rules")
    op.drop_index(op.f("ix_calculator_rules_legal_document_id"), table_name="calculator_rules")
    op.drop_table("calculator_rules")
