"""Read-only DB audit of reviewed reading articles; no model or embedding calls."""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.document_reading_links import reviewed_document_reading_links
from app.modules.tax_qa.domain.document_reading import content_digest, reading_targets, verified_reading_passages


async def audit(day):
    settings = get_settings()
    repository = PgVectorChunkRepository(get_session_factory())
    links = reviewed_document_reading_links()
    report = {"on_date": day.isoformat(), "paid_calls": 0, "articles": []}
    for link in links:
        for path in link["unchanged_articles"]:
            targets = reading_targets(f"{path} {link['original']}", day, links)
            passages = await repository.explanation_passages({(t.document, t.path) for t in targets}, day)
            verified = verified_reading_passages(passages, targets)
            # A synthetic nonzero vector checks SQL shape/model filters only;
            # its scores must not be reported as semantic retrieval quality.
            vector = [1.0, *([0.0] * (settings.embedding_dim - 1))]
            candidates = await repository.referenced_search(
                targets, vector, day, settings.local_embedding_model if settings.embedding_provider == "local"
                else settings.model_embedding
            )
            report["articles"].append({
                "requested_document": link["original"], "path": path,
                "verified_passages": [{"document": p.document_number, "chunk_id": p.chunk_id,
                                       "content_sha256": content_digest(p.content)} for p in verified],
                "restricted_candidates": [{"document": p.document_number, "path": p.structure_path,
                                           "reading_copy_of": p.reading_copy_of} for p in candidates],
                "passed": bool(verified) and bool(candidates),
            })
    report["passed"] = all(row["passed"] for row in report["articles"]) and bool(report["articles"])
    await get_engine().dispose()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--on-date", type=date.fromisoformat, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(audit(args.on_date))
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": result["passed"], "articles": len(result["articles"]), "paid_calls": 0}))


if __name__ == "__main__":
    main()
