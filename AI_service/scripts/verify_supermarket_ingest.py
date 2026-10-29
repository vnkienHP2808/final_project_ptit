"""Verify the targeted corpus addition and preservation of all previous retrieval inputs."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from sqlalchemy import func, select, text

from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument
from app.modules.ingestion.corpus import document_id_for
from tests.eval.corpus_snapshot import corpus_snapshot

ROOT = Path(__file__).resolve().parents[1]


async def run(args):
    before = json.loads(
        (ROOT / "docs/verification/SUPERMARKET_REMEDIATION_PREFLIGHT_V2_20261026.json").read_text(encoding="utf-8")
    )["before"]
    pack = json.loads((args.corpus / "catalog.json").read_text(encoding="utf-8"))
    additions = [e for e in pack["entries"] if e["ingest"]]
    ids = [document_id_for(e["key"]) for e in additions]
    factory = get_session_factory()
    original_after = await corpus_snapshot(factory, exclude_document_ids=ids)
    after = await corpus_snapshot(factory)
    checks = []
    async with factory() as db:
        await db.execute(text("SET TRANSACTION READ ONLY"))
        for entry, document_id in zip(additions, ids, strict=True):
            doc = await db.get(LegalDocument, document_id)
            levels = (
                await db.execute(
                    select(LegalChunk.level, func.count())
                    .where(LegalChunk.document_id == document_id)
                    .group_by(LegalChunk.level)
                )
            ).all()
            missing = await db.scalar(
                select(func.count())
                .select_from(LegalChunk)
                .where(
                    LegalChunk.document_id == document_id,
                    LegalChunk.level == "khoan",
                    (LegalChunk.embedding.is_(None))
                    | (LegalChunk.embedding_model.is_distinct_from("BAAI/bge-m3")),
                )
            )
            checks.append(
                {
                    "key": entry["key"],
                    "document_id": document_id,
                    "status": doc.status if doc else None,
                    "levels": dict(levels),
                    "missing_vectors": missing,
                }
            )
    passed = original_after == before and all(
        c["status"] == "active" and c["levels"].get("khoan", 0) > 0 and c["missing_vectors"] == 0
        for c in checks
    )
    output = {
        "paid_model_calls": 0,
        "before": before,
        "original_records_after": original_after,
        "after": after,
        "original_corpus_unchanged": original_after == before,
        "additions": checks,
        "passed": passed,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
    print(
        json.dumps(
            {
                "passed": passed,
                "original_corpus_unchanged": original_after == before,
                "counts": after["counts"],
                "additions": len(checks),
            },
            ensure_ascii=False,
        )
    )
    if not passed:
        raise ValueError("Targeted ingestion verification failed; inspect the report")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; preserve saved evidence")

    async def execute():
        try:
            await run(args)
        finally:
            await get_engine().dispose()

    asyncio.run(execute())


if __name__ == "__main__":
    main()
