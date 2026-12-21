"""Ngày hết hiệu lực của 587 đoạn luật đã sửa trên DB dev sau bản xuất `deploy/database/ai.sql.gz` (04/11/2026),
để DB triển khai (khôi phục từ bản xuất rồi nâng lên head) không trích luật đã bị thay thế. Dữ liệu ở
`0018_corpus_validity.json`, sinh bằng so sánh DB dev với bản xuất. Chỉ đặt ngày cho đoạn còn để trống: không dời ngày
đã có, không đụng đoạn không có trong kho (DB test trống thì không đổi gì).

Revision ID: 0018
Revises: 0017
"""

import json
from datetime import date
from pathlib import Path

import sqlalchemy as sa
from alembic import context, op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

DATA = Path(__file__).with_suffix(".json")


def changes() -> dict[str, list[str]]:
    return json.loads(DATA.read_text(encoding="utf-8"))["effective_to"]


def upgrade() -> None:
    if context.is_offline_mode():  # `upgrade --sql` builds an empty database: no passage to date
        return
    bind = op.get_bind()
    for day, ids in changes().items():
        bind.execute(sa.text("UPDATE legal_chunks SET effective_to = :day "
                             "WHERE id::text = ANY(:ids) AND effective_to IS NULL "
                             "AND (effective_from IS NULL OR effective_from < :day)"),
                     {"day": date.fromisoformat(day), "ids": ids})


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for day, ids in changes().items():
        bind.execute(sa.text("UPDATE legal_chunks SET effective_to = NULL "
                             "WHERE id::text = ANY(:ids) AND effective_to = :day"),
                     {"day": date.fromisoformat(day), "ids": ids})
