"""Index the foreign keys that lack a leading index.

Without an index on a referencing column, deleting or updating a referenced row
(for example an ai_jobs row or a chat message) must scan the whole child table.
This revision only adds indexes: no data or constraint changes, so it is safe on
a populated database and reversible.

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_ai_traces_job_id", "ai_traces", "job_id"),
    ("ix_chat_reviews_corrected_message_id", "chat_reviews", "corrected_message_id"),
    ("ix_legal_chunks_parent_chunk_id", "legal_chunks", "parent_chunk_id"),
    ("ix_tax_alerts_job_id", "tax_alerts", "job_id"),
    ("ix_tax_rules_legal_document_id", "tax_rules", "legal_document_id"),
)


def upgrade() -> None:
    for name, table, column in INDEXES:
        op.create_index(name, table, [column], unique=False)


def downgrade() -> None:
    for name, table, _column in reversed(INDEXES):
        op.drop_index(name, table_name=table)
