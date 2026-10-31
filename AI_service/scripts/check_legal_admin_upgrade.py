"""Read-only preconditions before `alembic upgrade 0008` on a populated `ai` database.

Prints counts only (never the connection URL). Exit 1 when an existing legal_documents/legal_chunks status would
violate the CHECK constraints added by 0008, or when an active chunk has no document_version_id. Retrieval is
unchanged by the feature (plan deviation 4), so there is no retrieval gate. Only SELECTs run, inside a READ ONLY
transaction.
Run: python scripts/check_legal_admin_upgrade.py (with the AI_service virtualenv)
"""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.modules.ingestion.domain.lifecycle import CHUNK_STATUSES, DOCUMENT_STATUSES  # noqa: E402


def evaluate(
    documents: dict[str, int], chunks: dict[str, int], active_chunks_without_version: int = 0
) -> tuple[bool, list[str]]:
    lines = [
        f"legal_documents by status: {documents}",
        f"legal_chunks by status: {chunks}",
        f"active legal_chunks without document_version_id: {active_chunks_without_version}",
    ]
    unknown_documents = sorted(set(documents) - set(DOCUMENT_STATUSES))
    unknown_chunks = sorted(set(chunks) - set(CHUNK_STATUSES))
    if unknown_documents:
        lines.append(f"BLOCKED: unknown document statuses {unknown_documents} (ck_legal_documents_status)")
    if unknown_chunks:
        lines.append(f"BLOCKED: unknown chunk statuses {unknown_chunks} (ck_legal_chunks_status)")
    if active_chunks_without_version:
        lines.append(f"BLOCKED: {active_chunks_without_version} active chunks have NULL document_version_id")
    ok = not unknown_documents and not unknown_chunks and not active_chunks_without_version
    lines.append("OK" if ok else "BLOCKED")
    return ok, lines


async def check(engine) -> tuple[bool, list[str]]:
    async with engine.connect() as conn:
        await conn.execute(text("SET TRANSACTION READ ONLY"))
        document_rows = await conn.execute(text("SELECT status, count(*) FROM legal_documents GROUP BY status"))
        documents = dict(document_rows.all())
        chunk_rows = await conn.execute(text("SELECT status, count(*) FROM legal_chunks GROUP BY status"))
        chunks = dict(chunk_rows.all())
        orphans = (
            await conn.execute(
                text("SELECT count(*) FROM legal_chunks WHERE status = 'active' AND document_version_id IS NULL")
            )
        ).scalar_one()
        await conn.rollback()
    return evaluate(documents, chunks, int(orphans))


async def main() -> int:
    from app.infrastructure.persistence.database import get_engine

    engine = get_engine()
    try:
        ok, lines = await check(engine)
    finally:
        await engine.dispose()
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
