"""Fill `legal_document_versions.outline` (migration 0013) for versions ingested before it: the preamble and the
Chương/Mục headings of the reading view (spec 2026-11-19-legal-reader §3.1).

Each version's file is read again from MinIO and parsed as at ingestion; nothing else changes (no chunk, no
embedding). A version is written only when the parsed articles are exactly its stored article chunks, in order;
otherwise it is skipped and reported (the page then shows no Chương and no preamble for it).

    uv run --no-sync python scripts/backfill_outline.py              # dry run: report only
    uv run --no-sync python scripts/backfill_outline.py --apply      # write
    uv run --no-sync python scripts/backfill_outline.py --only 113/VBHN-VPQH --show

Only versions with article chunks are read (an official letter has no outline) and only those whose outline is
still empty, unless --force.
"""

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, update  # noqa: E402

from app.infrastructure.persistence.database import get_session_factory  # noqa: E402
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentVersion  # noqa: E402
from app.infrastructure.storage.minio import download_object  # noqa: E402
from app.modules.ingestion.domain.clean import clean_legal_text  # noqa: E402
from app.modules.ingestion.domain.outline import build_outline  # noqa: E402
from app.modules.ingestion.domain.reading import ARTICLE_PATH  # noqa: E402
from app.modules.ingestion.domain.structure import parse_structure  # noqa: E402
from app.modules.ingestion.extract import extract_text  # noqa: E402


async def versions(session, only: str | None, force: bool) -> list[tuple[str, str, str]]:
    has_articles = select(LegalChunk.id).where(LegalChunk.document_version_id == LegalDocumentVersion.id,
                                               LegalChunk.level == "dieu").exists()
    query = (select(LegalDocument.document_number, LegalDocumentVersion.id, LegalDocumentVersion.minio_key)
             .join(LegalDocument, LegalDocument.id == LegalDocumentVersion.document_id)
             .where(has_articles, LegalDocumentVersion.review_status.in_(("published", "in_review"))))
    if not force:
        query = query.where(LegalDocumentVersion.outline == {})
    if only:
        query = query.where(LegalDocument.document_number == only)
    return [tuple(row) for row in (await session.execute(query.order_by(LegalDocument.document_number))).all()]


async def stored_articles(session, version_id: str) -> list[str]:
    paths = await session.scalars(
        select(LegalChunk.structure_path).where(LegalChunk.document_version_id == version_id,
                                                LegalChunk.level == "dieu").order_by(LegalChunk.order_no))
    return [p for p in paths if ARTICLE_PATH.match(p)]


async def outline_of(key: str) -> tuple[dict, list[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        path = await download_object(key, Path(tmp))
        parsed = parse_structure(clean_legal_text(extract_text(path)))
    return build_outline(parsed), [f"Điều {a.number}" for a in parsed.articles]


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write the outlines (default: dry run)")
    parser.add_argument("--only", help="one document number")
    parser.add_argument("--force", action="store_true", help="also versions that already have an outline")
    parser.add_argument("--show", action="store_true", help="print each outline")
    args = parser.parse_args()
    report = {"written" if args.apply else "would_write": [], "skipped": []}
    factory = get_session_factory()
    async with factory() as session:
        todo = await versions(session, args.only, args.force)
    for number, version_id, key in todo:
        async with factory() as session:
            stored = await stored_articles(session, version_id)
            try:
                outline, parsed = await outline_of(key)
            except Exception as exc:  # a missing or unreadable file skips that version only
                report["skipped"].append({"document": number, "reason": f"{type(exc).__name__}: {exc}"[:200]})
                continue
            if parsed != stored:
                report["skipped"].append({"document": number, "reason": "articles_differ",
                                          "parsed": len(parsed), "stored": len(stored)})
                continue
            if args.show:
                print(json.dumps({"document": number, **outline}, ensure_ascii=False, indent=1))
            if args.apply:
                await session.execute(update(LegalDocumentVersion).where(LegalDocumentVersion.id == version_id)
                                      .values(outline=outline))
                await session.commit()
            report["written" if args.apply else "would_write"].append(
                {"document": number, "headings": len(outline["headings"]), "preamble": len(outline["preamble"])})
    done = report["written" if args.apply else "would_write"]
    print(json.dumps({"versions": len(todo), "ok": len(done), "skipped": report["skipped"],
                      "with_headings": sum(1 for d in done if d["headings"]),
                      "without_preamble": [d["document"] for d in done if not d["preamble"]]},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
