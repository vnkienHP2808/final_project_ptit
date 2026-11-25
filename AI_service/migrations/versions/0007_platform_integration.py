"""Platform integration: job ownership and update time, chat idempotency keys, chat session lock.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("ai_jobs", sa.Column("created_by", sa.BigInteger(), nullable=True))
    op.create_index("ix_ai_jobs_created_by", "ai_jobs", ["created_by"])
    # server_default keeps job inserts from not-yet-upgraded code working during a rolling upgrade.
    op.add_column(
        "ai_jobs",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
    )
    op.execute("UPDATE ai_jobs SET updated_at = coalesce(finished_at, started_at, created_at)")
    op.alter_column("ai_jobs", "updated_at", nullable=False)
    op.create_index("ix_ai_jobs_status_updated", "ai_jobs", ["status", "updated_at"])

    op.add_column("chat_sessions", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "chat_idempotency_keys",
        sa.Column("principal", sa.String(100), primary_key=True),
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("message_id", UUID(as_uuid=False), nullable=True),
        sa.Column("response", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('running', 'done')", name="ck_chat_idempotency_keys_status"),
    )
    op.create_index("ix_chat_idempotency_keys_expires", "chat_idempotency_keys", ["expires_at"])


def downgrade():
    op.drop_index("ix_chat_idempotency_keys_expires", table_name="chat_idempotency_keys")
    op.drop_table("chat_idempotency_keys")
    op.drop_column("chat_sessions", "locked_until")
    op.drop_index("ix_ai_jobs_status_updated", table_name="ai_jobs")
    op.drop_column("ai_jobs", "updated_at")
    op.drop_index("ix_ai_jobs_created_by", table_name="ai_jobs")
    op.drop_column("ai_jobs", "created_by")
