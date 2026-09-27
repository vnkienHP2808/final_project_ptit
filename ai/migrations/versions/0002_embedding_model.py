"""Record which embedding model produced each chunk vector.

Vectors from different models are not comparable, so retrieval filters on the active model and
scripts/reembed.py re-embeds chunks after a model change. Existing vectors were all produced by
openai/text-embedding-3-large (the only provider before this revision) and are backfilled as such.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

PREVIOUS_MODEL = "openai/text-embedding-3-large"


def upgrade() -> None:
    op.add_column("legal_chunks", sa.Column("embedding_model", sa.String(length=200), nullable=True))
    op.create_index(op.f("ix_legal_chunks_embedding_model"), "legal_chunks", ["embedding_model"], unique=False)
    op.execute(
        sa.text("UPDATE legal_chunks SET embedding_model = :model WHERE embedding IS NOT NULL").bindparams(
            model=PREVIOUS_MODEL
        )
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_legal_chunks_embedding_model"), table_name="legal_chunks")
    op.drop_column("legal_chunks", "embedding_model")
