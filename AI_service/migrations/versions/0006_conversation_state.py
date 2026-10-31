"""Persist source-attributed conversation snapshots on AI chat messages.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("chat_messages", sa.Column("conversation_state", JSONB(), nullable=False, server_default="{}"))


def downgrade():
    op.drop_column("chat_messages", "conversation_state")
