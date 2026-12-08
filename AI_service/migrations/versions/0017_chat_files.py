"""Chữ đọc ra từ file người dùng đính kèm vào cuộc trò chuyện (spec 2026-11-30-chat-file-attachments §2.2); không lưu
file gốc. Xóa phiên thì xóa theo.

Revision ID: 0017
Revises: 0016
"""

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_files",
        sa.Column("id", sa.UUID(as_uuid=False), primary_key=True),
        sa.Column("session_id", sa.String(100), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=True),
        sa.Column("chars", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('text', 'sheet', 'image', 'scan')", name="ck_chat_files_kind"),
        sa.CheckConstraint("chars >= 0", name="ck_chat_files_chars"),
    )
    op.create_index("ix_chat_files_session_id", "chat_files", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_chat_files_session_id", table_name="chat_files")
    op.drop_table("chat_files")
