"""Actions the tax agent proposed and the user confirms (spec 2026-11-21-agent-confirmed-actions §3.4). AI never
writes the ERP: Java claims a row, writes the ERP, then reports the outcome here.

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

STATUSES = ("proposed", "expired", "dismissed", "superseded", "claimed", "applied", "stale", "failed",
            "undo_claimed", "undone")
OUTCOMES = ("applied", "stale", "failed", "undone", "undo_stale", "undo_failed")


def quoted(values):
    return ", ".join(f"'{v}'" for v in values)


def upgrade():
    op.create_table(
        "agent_actions",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("session_id", sa.String(100), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("turn_id", sa.UUID(as_uuid=False), nullable=False),
        sa.Column("message_id", sa.UUID(as_uuid=False), sa.ForeignKey("chat_messages.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("label", sa.String(8), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("target_key", sa.String(60), nullable=False),
        sa.Column("target", JSONB(), nullable=False),
        sa.Column("before", JSONB(), nullable=False),
        sa.Column("after", JSONB(), nullable=False),
        sa.Column("evidence", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", sa.String(20), nullable=False, server_default="proposed"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claim_token", sa.UUID(as_uuid=False), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claimed_by", sa.BigInteger(), nullable=True),
        sa.Column("outcome", sa.String(20), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("undo_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("kind IN ('set_product_tax_category', 'update_company_tax_profile')",
                           name="ck_agent_actions_kind"),
        sa.CheckConstraint(f"status IN ({quoted(STATUSES)})", name="ck_agent_actions_status"),
        sa.CheckConstraint(f"outcome IS NULL OR outcome IN ({quoted(OUTCOMES)})", name="ck_agent_actions_outcome"),
    )
    op.create_index("ix_agent_actions_session", "agent_actions", ["session_id", "turn_id"])
    op.create_index("ix_agent_actions_message", "agent_actions", ["message_id"])
    op.create_index("ix_agent_actions_user_status", "agent_actions", ["user_id", "status"])
    op.create_index("uq_agent_actions_open_target", "agent_actions", ["session_id", "kind", "target_key"],
                    unique=True, postgresql_where=sa.text("status = 'proposed'"))


def downgrade():
    op.drop_index("uq_agent_actions_open_target", table_name="agent_actions",
                  postgresql_where=sa.text("status = 'proposed'"))
    op.drop_index("ix_agent_actions_user_status", table_name="agent_actions")
    op.drop_index("ix_agent_actions_message", table_name="agent_actions")
    op.drop_index("ix_agent_actions_session", table_name="agent_actions")
    op.drop_table("agent_actions")
