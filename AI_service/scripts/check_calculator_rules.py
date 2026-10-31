"""Read-only drift report: calculator rules whose legal basis no longer passes the layer-a check (spec 5.1).

Prints a table of the rules with problems for the tax year (default: this year). Exit 0 when none, 2 otherwise.
Only SELECTs run, in a READ ONLY transaction that is rolled back. Prints no connection URL.
Run: python scripts/check_calculator_rules.py [tax_year]
"""

import asyncio
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.infrastructure.persistence.calculator_rule_repository import layer_a_problems  # noqa: E402
from app.infrastructure.persistence.models import (  # noqa: E402
    CalculatorRule,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
)

_GONE = LegalChunk(status="missing")  # stand-in for a deleted chunk row (any non-active status)


async def drift(session_factory, tax_year: int) -> list[dict]:
    async with session_factory() as session:
        await session.execute(text("SET TRANSACTION READ ONLY"))
        found = (await session.execute(
            select(CalculatorRule, LegalDocument, LegalChunk)
            .join(LegalDocument, LegalDocument.id == CalculatorRule.legal_document_id)
            .outerjoin(LegalChunk, LegalChunk.id == CalculatorRule.chunk_id)
            .where(CalculatorRule.status != "retired")
            .order_by(CalculatorRule.rule_key, CalculatorRule.period_from))).all()
        incoming: dict[str, set[str]] = defaultdict(set)
        for relation_id, related_id in (await session.execute(
            select(LegalDocumentRelation.id, LegalDocumentRelation.related_document_id)
            .where(LegalDocumentRelation.related_document_id.in_({document.id for _, document, _ in found}))
        )).all():
            incoming[related_id].add(relation_id)
        rows = []
        for rule, document, chunk in found:
            # a missing chunk row is reported like a chunk that is no longer effective
            problems = layer_a_problems(rule, document, chunk or _GONE, incoming[document.id], tax_year)
            if problems:
                rows.append({"rule_key": rule.rule_key, "period_from": rule.period_from, "status": rule.status,
                             "problems": list(problems)})
        await session.rollback()
    return rows


def main() -> int:
    from app.infrastructure.persistence.database import get_session_factory

    sys.stdout.reconfigure(encoding="utf-8")
    year = int(sys.argv[1]) if len(sys.argv) > 1 else date.today().year
    try:
        rows = asyncio.run(drift(get_session_factory(), year))
    except SQLAlchemyError as exc:
        print(f"Database error ({type(exc).__name__}); drift not checked.")
        return 2
    if not rows:
        print(f"No drift for tax year {year}.")
        return 0
    print(f"{'rule_key':<42}{'from':<7}{'status':<24}problems")
    for row in rows:
        print(f"{row['rule_key']:<42}{row['period_from']:<7}{row['status']:<24}{', '.join(row['problems'])}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
