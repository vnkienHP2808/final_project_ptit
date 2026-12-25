"""Memory v2 (research 2026-11-17-memory-v2-research, decided 17/11): habits learned from several conversations with
their evidence, memory topics, and an embedding of each user question so past conversations can be searched.

Revision ID: 0012
Revises: 0011
"""

import pgvector.sqlalchemy.vector
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user_memories", sa.Column("topic", sa.String(40), nullable=True))
    op.add_column("user_memories", sa.Column("evidence", JSONB(), nullable=False,
                                             server_default=sa.text("'{}'::jsonb")))
    op.drop_constraint("ck_user_memories_kind", "user_memories", type_="check")
    op.create_check_constraint("ck_user_memories_kind", "user_memories",
                               "kind IN ('address', 'preference', 'fact', 'correction', 'habit')")
    op.add_column("chat_messages", sa.Column("embedding", pgvector.sqlalchemy.vector.VECTOR(dim=1024), nullable=True))


def downgrade():
    op.drop_column("chat_messages", "embedding")
    op.execute("DELETE FROM user_memories WHERE kind = 'habit'")
    op.drop_constraint("ck_user_memories_kind", "user_memories", type_="check")
    op.create_check_constraint("ck_user_memories_kind", "user_memories",
                               "kind IN ('address', 'preference', 'fact', 'correction')")
    op.drop_column("user_memories", "evidence")
    op.drop_column("user_memories", "topic")
