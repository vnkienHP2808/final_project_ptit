"""Answers an expert corrected, kept as cases every account's similar questions learn from (research
2026-11-17-user-memory-research §4.3: the system-wide tier learns only through expert review, decided 17/11).

Revision ID: 0011
Revises: 0010
"""

import pgvector.sqlalchemy.vector
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "answer_cases",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("message_id", UUID(as_uuid=False), nullable=True),  # the answer the expert corrected
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("wrong_answer", sa.Text(), nullable=False),
        sa.Column("corrected_answer", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("embedding", pgvector.sqlalchemy.vector.VECTOR(dim=1024), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_by", sa.BigInteger(), nullable=True),  # the reviewer (ERP users.id)
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["message_id"], ["chat_messages.id"], ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('active', 'retired')", name="ck_answer_cases_status"),
    )
    op.create_index(op.f("ix_answer_cases_message_id"), "answer_cases", ["message_id"], unique=True)
    op.create_index("ix_answer_cases_status", "answer_cases", ["status"])


def downgrade():
    op.drop_index("ix_answer_cases_status", table_name="answer_cases")
    op.drop_index(op.f("ix_answer_cases_message_id"), table_name="answer_cases")
    op.drop_table("answer_cases")
