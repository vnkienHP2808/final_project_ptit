"""Reading view of a legal document (spec 2026-11-19-legal-reader §3.1): each version keeps its enacting preamble and
its Chương/Mục headings, which the chunks do not store. Chunks, embeddings and retrieval are unchanged.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("legal_document_versions", sa.Column("outline", JSONB(), nullable=False,
                                                       server_default=sa.text("'{}'::jsonb")))


def downgrade():
    op.drop_column("legal_document_versions", "outline")
