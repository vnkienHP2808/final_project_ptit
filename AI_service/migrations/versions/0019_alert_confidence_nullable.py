"""tax_alerts.confidence được để trống: cảnh báo do model đưa ra không có độ tin cậy đo được (21/12/2026: con số 0,8
cố định hiện trên mọi cảnh báo, người dùng đọc như điểm thật). Cảnh báo của tầng luật vẫn ghi 1. Không đổi dữ liệu đã
có; CHECK `confidence >= 0 AND confidence <= 1` giữ nguyên (NULL vẫn qua).

Revision ID: 0019
Revises: 0018
"""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("tax_alerts", "confidence", existing_type=sa.Float(), nullable=True)


def downgrade() -> None:
    # Cảnh báo model ghi sau 0019 không có độ tin cậy; trước 0019 chúng mang 0,8.
    op.execute("UPDATE tax_alerts SET confidence = 0.8 WHERE confidence IS NULL")
    op.alter_column("tax_alerts", "confidence", existing_type=sa.Float(), nullable=False)
