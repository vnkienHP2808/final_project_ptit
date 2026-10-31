"""Read-only audit of amendment metadata and context expansion; no providers.

    .venv/Scripts/python.exe -X utf8 scripts/audit_legal_context.py --on-date 2026-10-23
    # Optional: --document '68/2026/NĐ-CP' --article 'Điều 4' --output NEW.json

The output proves context coverage only, not legal answer correctness.
"""

import argparse
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import or_, select, text  # noqa: E402

from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository, as_passage  # noqa: E402
from app.infrastructure.persistence.database import get_session_factory  # noqa: E402
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation  # noqa: E402
from app.modules.tax_qa.retrieval import RetrievalService  # noqa: E402
from app.shared.errors import IncompleteLegalContext  # noqa: E402


async def audit(on_date: date, document: str | None, article: str | None, budget: int) -> dict:
    factory = get_session_factory()

    @asynccontextmanager
    async def read_only():
        async with factory() as session:
            await session.execute(text("SET TRANSACTION READ ONLY"))
            yield session

    async with read_only() as session:
        relations = (await session.scalars(select(LegalDocumentRelation))).all()
        documents = {d.id: d for d in await session.scalars(select(LegalDocument))}
        issues = []
        for relation in relations:
            source, target = documents[relation.document_id], documents[relation.related_document_id]
            reasons = []
            if not relation.affected_paths:
                reasons.append("unknown_affected_paths")
            if not (relation.effective_from or source.effective_from):
                reasons.append("unknown_effective_date")
            effective = relation.effective_from or source.effective_from
            if relation.relation_type in {"replaces", "repeals"} and effective and effective <= on_date:
                if target.status == "active" and (not target.effective_to or target.effective_to > on_date):
                    reasons.append("replacement_overlaps_active_target")
            if reasons:
                issues.append(
                    {
                        "source": source.document_number,
                        "target": target.document_number,
                        "relation_type": relation.relation_type,
                        "issues": reasons,
                    }
                )
        result = {
            "on_date": on_date.isoformat(),
            "read_only": True,
            "model_calls": 0,
            "relations": len(relations),
            "metadata_issues": issues,
            "limitations": [
                "Unrecorded amendment/repeal relations cannot be discovered by graph traversal.",
                "Unknown scope is retained conservatively and may exceed the context budget.",
            ],
        }
        if document:
            if not article:
                raise ValueError("--document requires --article")
            rows = (
                await session.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(
                        LegalDocument.document_number == document,
                        LegalChunk.level == "khoan",
                        LegalChunk.status == "active",
                        or_(
                            LegalChunk.structure_path == article,
                            LegalChunk.structure_path.startswith(article + " >"),
                            LegalChunk.structure_path.startswith(article + " (phần "),
                        ),
                    )
                    .order_by(LegalChunk.order_no, LegalChunk.id)
                )
            ).all()
            if not rows:
                raise ValueError("No matching active source clauses")
            # Audit one article, not the original benchmark questions or answers.
            seeds = [as_passage(chunk, doc) for chunk, doc in rows]
            try:
                passages = await RetrievalService(PgVectorChunkRepository(read_only), None).expand_context(
                    seeds, budget, on_date=on_date
                )
                result["context"] = {
                    "status": "complete",
                    "tokens": sum(c.token_count for c in passages),
                    "passages": [c.to_state() for c in passages],
                }
            except IncompleteLegalContext as exc:
                result["context"] = {"status": "incomplete", "reason": str(exc)}
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--on-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--document")
    parser.add_argument("--article")
    parser.add_argument("--budget", type=int, default=6000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = asyncio.run(audit(args.on_date, args.document, args.article, args.budget))
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
    context = result.get("context", {})
    print(
        json.dumps(
            {
                "relations": result["relations"],
                "metadata_issues": len(result["metadata_issues"]),
                "context_status": context.get("status"),
                "tokens": context.get("tokens"),
                "passages": [
                    {k: c[k] for k in ("document_number", "structure_path", "context_role")}
                    for c in context.get("passages", [])
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
