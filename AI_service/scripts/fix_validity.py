"""Set the end of validity of legal documents (or of single articles) that newer documents in the corpus repeal.

    uv run --no-sync python scripts/fix_validity.py            # dry run: reads only, prints what would change
    uv run --no-sync python scripts/fix_validity.py --apply    # writes, in one transaction
    ... --plan scripts/validity_plan_2026-12-18.json           # another plan (default: validity_plan.json, October)

The plan lists each change with the clause of the repealing document that justifies it. The
script never moves a date later and never touches rows that already end earlier. Retrieval reads both
`legal_documents.effective_to` and `legal_chunks.effective_to`, so a document-level end is copied to its chunks.
"""

# ruff: noqa: E501  (long SQL and Vietnamese evidence strings)
import argparse
import asyncio
import json
import sys
from datetime import date
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import get_session_factory  # noqa: E402

PLAN = Path(__file__).parent / "validity_plan.json"

DOC_SQL = text("""
    SELECT d.id::text, d.effective_from, d.effective_to,
           (SELECT count(*) FROM legal_chunks c WHERE c.document_id = d.id AND (c.effective_to IS NULL OR c.effective_to > :to)) AS chunks
    FROM legal_documents d WHERE d.document_number = :number
""")
ARTICLE_SQL = text("""
    SELECT c.id::text, c.structure_path, c.effective_to
    FROM legal_chunks c JOIN legal_documents d ON d.id = c.document_id
    WHERE d.document_number = :number
      AND c.structure_path ~ :pattern
      AND (c.effective_to IS NULL OR c.effective_to > :to)
""")


def path_pattern(item: dict) -> str:
    """Regex on structure_path: the item's own `path_pattern` (a clause, an appendix), or its whole articles."""
    return item.get("path_pattern") or f"^Điều ({'|'.join(str(n) for n in item['articles'])})([^0-9]|$)"


async def main(apply: bool, plan_file: Path = PLAN) -> int:
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    changed_docs = changed_chunks = 0
    async with get_session_factory()() as session:
        for item in plan["document_level"]:
            to = date.fromisoformat(item["effective_to"])
            rows = (await session.execute(DOC_SQL, {"number": item["document"], "to": to})).all()
            if len(rows) != 1:
                print(f"SKIP {item['document']}: {len(rows)} documents match")
                continue
            doc_id, start, current, chunks = rows[0]
            if start and to <= start:
                print(f"SKIP {item['document']}: end {to} is not after start {start}")
                continue
            if current and current <= to:
                print(f"KEEP {item['document']}: already ends {current}")
                continue
            print(
                f"DOC  {item['document']}: effective_to {current} -> {to} ({chunks} chunks)  [{item['evidence'][:70]}]"
            )
            changed_docs += 1
            changed_chunks += chunks
            if apply:
                await session.execute(
                    text("UPDATE legal_documents SET effective_to = :to, updated_at = now() WHERE id = :id"),
                    {"to": to, "id": doc_id},
                )
                await session.execute(
                    text(
                        "UPDATE legal_chunks SET effective_to = :to WHERE document_id = :id "
                        "AND (effective_to IS NULL OR effective_to > :to)"
                    ),
                    {"to": to, "id": doc_id},
                )
        for item in plan["article_level"]:
            to = date.fromisoformat(item["effective_to"])
            pattern = path_pattern(item)
            rows = (
                await session.execute(ARTICLE_SQL, {"number": item["document"], "pattern": pattern, "to": to})
            ).all()
            print(
                f"ART  {item['document']} {pattern} -> {to}: {len(rows)} chunks  [{item['evidence'][:70]}]"
            )
            changed_chunks += len(rows)
            if apply and rows:
                await session.execute(
                    text("UPDATE legal_chunks SET effective_to = :to WHERE id::text = ANY(:ids)"),
                    {"to": to, "ids": [r[0] for r in rows]},
                )
        if apply:
            await session.commit()
        else:
            await session.rollback()
    mode = "APPLIED" if apply else "DRY RUN (nothing written)"
    print(f"\n{mode}: {changed_docs} documents, {changed_chunks} chunks")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--plan", type=Path, default=PLAN)
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.apply, args.plan)))
