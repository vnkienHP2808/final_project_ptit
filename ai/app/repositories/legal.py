from datetime import date

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_tables import LegalChunk, LegalDocument, LegalDocumentRelation


async def get_document(session: AsyncSession, document_id: str) -> LegalDocument | None:
    return await session.get(LegalDocument, document_id)


async def replace_chunks(session: AsyncSession, document_id: str, chunks: list[LegalChunk]) -> None:
    """Idempotent re-ingestion: drop previous chunks of the document, then insert parents before children.

    A transaction-scoped advisory lock per document serialises concurrent ingestions of the same document,
    so the second DELETE sees (and removes) the first one's committed chunks instead of leaving duplicates.
    """
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(document_id))))
    await session.execute(delete(LegalChunk).where(LegalChunk.document_id == document_id))
    parents = [c for c in chunks if c.parent_chunk_id is None]
    children = [c for c in chunks if c.parent_chunk_id is not None]
    session.add_all(parents)
    await session.flush()
    session.add_all(children)
    await session.flush()


async def supersede(session: AsyncSession, new_document: LegalDocument, old_document_ids: list[str]) -> list[str]:
    superseded: list[str] = []
    for old_id in old_document_ids:
        old = await session.get(LegalDocument, old_id)
        if old is None or old_id == new_document.id:
            continue
        starts = new_document.effective_from
        if starts and (old.effective_to is None or old.effective_to > starts):
            old.effective_to = starts
        if starts is None or starts <= date.today():
            old.status = "superseded"
            await session.execute(
                update(LegalChunk).where(LegalChunk.document_id == old_id).values(status="superseded")
            )
        # else: the old document stays in force until effective_to; the effectivity filter switches over.
        session.add(
            LegalDocumentRelation(document_id=new_document.id, related_document_id=old_id, relation_type="replaces")
        )
        superseded.append(old_id)
    return superseded


async def superseded_by(session: AsyncSession, document_id: str) -> list[str]:
    rows = await session.scalars(
        select(LegalDocumentRelation.document_id).where(
            LegalDocumentRelation.related_document_id == document_id,
            LegalDocumentRelation.relation_type == "replaces",
        )
    )
    return list(rows)


def validity_status(document: LegalDocument, on: date) -> str:
    """Effective status on a given day, combining the stored status with the effectivity window."""
    if document.status in {"superseded", "failed", "pending"}:
        return document.status
    if document.effective_from and on < document.effective_from:
        return "not_yet_effective"
    if document.effective_to and on >= document.effective_to:
        return "expired"
    return "active"
