"""Documents the web search named and the corpus lacks, for TAX_REVIEWER to add (spec 2026-11-20-web-search §4.5).
No question, company or user is stored: only what identifies the document and how often it was met.

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "corpus_suggestions",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("document_number", sa.String(100), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("seen_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("handled_by", sa.BigInteger(), nullable=True),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.CheckConstraint("status IN ('open', 'dismissed', 'ingested')", name="ck_corpus_suggestions_status"),
        sa.CheckConstraint("kind IN ('official', 'secondary')", name="ck_corpus_suggestions_kind"),
        sa.CheckConstraint("seen_count >= 1", name="ck_corpus_suggestions_seen_count"),
    )
    op.create_index("uq_corpus_suggestions_open_number", "corpus_suggestions", ["document_number"], unique=True,
                    postgresql_where=sa.text("status = 'open'"))
    op.create_index("ix_corpus_suggestions_status_seen", "corpus_suggestions", ["status", "seen_count"])


def downgrade():
    op.drop_index("ix_corpus_suggestions_status_seen", table_name="corpus_suggestions")
    op.drop_index("uq_corpus_suggestions_open_number", table_name="corpus_suggestions",
                  postgresql_where=sa.text("status = 'open'"))
    op.drop_table("corpus_suggestions")
