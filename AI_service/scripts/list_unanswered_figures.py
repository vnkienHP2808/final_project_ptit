"""Questions about the shop's figures the assistant could not answer, grouped by what was missing. Read only, free.

    python scripts/list_unanswered_figures.py             # the last 30 days
    python scripts/list_unanswered_figures.py --days 7

The groups asked most are what to add next to app/modules/tax_qa/domain/business_catalog.py.
"""

import argparse
import asyncio
import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

OUTCOMES = {"cannot": "bảng số liệu chưa có", "unclear": "không đọc rõ kỳ hoặc phần được hỏi",
            "not_found": "không tìm thấy tên", "unavailable": "không đọc được ERP",
            "unread": "model không đọc được câu"}


def grouped(payloads: list[str]) -> dict[tuple[str, str | None], Counter]:
    """(outcome, about) -> how often each question was asked; answered and refused ones are left out."""
    groups: dict[tuple[str, str | None], Counter] = defaultdict(Counter)
    for payload in payloads:
        data = json.loads(payload)
        if data.get("outcome") in OUTCOMES:
            group = data["outcome"], data.get("about") or data.get("error")
            groups[group][data.get("question") or "(không lưu câu)"] += 1
    return groups


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=30)
    args = parser.parse_args(argv)

    from sqlalchemy import select

    from app.infrastructure.persistence.database import get_session_factory
    from app.infrastructure.persistence.models import AITrace

    async with get_session_factory()() as session:
        payloads = list(await session.scalars(select(AITrace.output_excerpt).where(
            AITrace.node_name == "business_data_answer", AITrace.output_excerpt.is_not(None),
            AITrace.created_at >= datetime.now(UTC) - timedelta(days=args.days))))
    groups = grouped(payloads)
    print(f"{len(payloads)} câu đã đi qua luồng số liệu trong {args.days} ngày, "
          f"{sum(c.total() for c in groups.values())} câu chưa trả lời được")
    for (outcome, about), questions in sorted(groups.items(), key=lambda g: -g[1].total()):
        print(f"\n{questions.total()} câu: {OUTCOMES[outcome]}{f' ({about})' if about else ''}")
        for question, count in questions.most_common(20):
            print(f"  {count}x {question}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(asyncio.run(main()))
