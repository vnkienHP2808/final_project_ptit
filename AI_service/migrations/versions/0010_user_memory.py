"""Per-account memory of the assistant: how each user wants to be addressed, their stable preferences and facts, and
the corrections they made (research 2026-11-17-user-memory-research §4.2, decided 17/11). On by default per user.

Revision ID: 0010
Revises: 0009
"""

import pgvector.sqlalchemy.vector
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_memories",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),  # ERP users.id (logical reference)
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("value", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column("source_message_id", UUID(as_uuid=False), nullable=True),
        sa.Column("embedding", pgvector.sqlalchemy.vector.VECTOR(dim=1024), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("superseded_by", UUID(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["source_message_id"], ["chat_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["superseded_by"], ["user_memories.id"], ondelete="SET NULL"),
        sa.CheckConstraint("kind IN ('address', 'preference', 'fact', 'correction')", name="ck_user_memories_kind"),
        sa.CheckConstraint("status IN ('active', 'superseded')", name="ck_user_memories_status"),
        sa.CheckConstraint("char_length(content) BETWEEN 1 AND 500", name="ck_user_memories_content"),
    )
    op.create_index("ix_user_memories_user_status_kind", "user_memories", ["user_id", "status", "kind"])
    op.create_index(op.f("ix_user_memories_source_message_id"), "user_memories", ["source_message_id"])
    op.create_index(op.f("ix_user_memories_superseded_by"), "user_memories", ["superseded_by"])
    op.create_table(
        "user_memory_settings",
        sa.Column("user_id", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )


def downgrade():
    op.drop_table("user_memory_settings")
    op.drop_index(op.f("ix_user_memories_superseded_by"), table_name="user_memories")
    op.drop_index(op.f("ix_user_memories_source_message_id"), table_name="user_memories")
    op.drop_index("ix_user_memories_user_status_kind", table_name="user_memories")
    op.drop_table("user_memories")
