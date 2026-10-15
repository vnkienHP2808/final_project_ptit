import hashlib
import json
from datetime import date

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.ai_tables import (
    ChatCitation,
    ChatMessage,
    ChatSession,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
    LegalDocumentVersion,
    TaxAlert,
    TaxAlertCitation,
    TaxRule,
)


async def invalidate_citations(session: AsyncSession, chunk_ids: list[str]) -> None:
    """Keep evidence, but send approved answers back for review and retire stale tax conclusions."""
    if not chunk_ids:
        return
    replacement = aliased(ChatMessage)
    has_correction = (
        select(replacement.id)
        .where(
            replacement.reply_to_message_id == ChatMessage.id,
            replacement.role == "expert",
            replacement.review_status == "approved",
        )
        .exists()
    )
    sources = list(
        await session.scalars(
            select(ChatMessage)
            .join(ChatCitation, ChatCitation.message_id == ChatMessage.id)
            .where(ChatCitation.chunk_id.in_(chunk_ids), ChatMessage.review_status == "approved", ~has_correction)
        )
    )
    messages = list({m.reply_to_message_id or m.id for m in sources})
    expert_ids = [m.id for m in sources if m.reply_to_message_id]
    if expert_ids:
        await session.execute(
            update(ChatMessage)
            .where(ChatMessage.id.in_(expert_ids))
            .values(review_status="pending", needs_expert=False, review_reason="Legal basis changed")
        )
    await session.execute(
        update(ChatMessage)
        .where(ChatMessage.id.in_(messages), ChatMessage.review_status == "approved")
        .values(review_status="pending", needs_expert=True, review_reason="Legal basis changed")
    )
    pending_sessions = select(ChatMessage.session_id).where(
        ChatMessage.id.in_(messages), ChatMessage.needs_expert.is_(True)
    )
    await session.execute(
        update(ChatSession).where(ChatSession.id.in_(pending_sessions)).values(status="pending_expert")
    )
    alerts = select(TaxAlertCitation.alert_id).where(TaxAlertCitation.chunk_id.in_(chunk_ids))
    await session.execute(
        update(TaxAlert).where(TaxAlert.id.in_(alerts), TaxAlert.status == "open").values(status="stale")
    )


async def get_document(session: AsyncSession, document_id: str) -> LegalDocument | None:
    return await session.get(LegalDocument, document_id)


async def replace_chunks(session: AsyncSession, document_id: str, chunks: list[LegalChunk]) -> None:
    """Idempotent ingestion with immutable versions; original cited chunks are never deleted."""
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(document_id))))
    document = await session.get(LegalDocument, document_id)
    if document is None:
        raise ValueError("Document does not exist")
    snapshot = {
        name: str(value) if isinstance(value, date) else value
        for name in (
            "document_number",
            "title",
            "document_type",
            "issuer",
            "issued_date",
            "effective_from",
            "effective_to",
            "source_type",
        )
        for value in (getattr(document, name),)
    }
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "metadata": snapshot,
                "file": document.minio_key,
                "chunks": [
                    (c.structure_path, c.level, c.order_no, c.content, c.embedding_model, c.tax_types) for c in chunks
                ],
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    previous = await session.scalar(
        select(LegalDocumentVersion)
        .where(LegalDocumentVersion.document_id == document_id)
        .order_by(LegalDocumentVersion.version_no.desc())
        .limit(1)
    )
    if previous is not None and previous.content_hash == fingerprint:
        return
    old_ids = list(
        await session.scalars(
            select(LegalChunk.id).where(LegalChunk.document_id == document_id, LegalChunk.status == "active")
        )
    )
    await invalidate_citations(session, old_ids)
    await session.execute(
        update(LegalChunk)
        .where(LegalChunk.document_id == document_id, LegalChunk.status == "active")
        .values(status="archived")
    )
    if previous is not None:
        await session.execute(update(TaxRule).where(TaxRule.legal_version_id == previous.id).values(is_active=False))
    version = LegalDocumentVersion(
        document_id=document_id,
        version_no=previous.version_no + 1 if previous else 1,
        content_hash=fingerprint,
        minio_key=document.minio_key,
        metadata_snapshot=snapshot,
    )
    session.add(version)
    await session.flush()
    for chunk in chunks:
        chunk.document_version_id = version.id
        chunk.effective_from = document.effective_from
        chunk.effective_to = document.effective_to
    parents = [c for c in chunks if c.parent_chunk_id is None]
    children = [c for c in chunks if c.parent_chunk_id is not None]
    session.add_all(parents)
    await session.flush()
    session.add_all(children)
    await session.flush()


async def supersede(session: AsyncSession, new_document: LegalDocument, old_document_ids: list[str]) -> list[str]:
    superseded: list[str] = []
    for old_id in dict.fromkeys(old_document_ids):
        old = await session.get(LegalDocument, old_id)
        if old is None or old_id == new_document.id:
            continue
        starts = new_document.effective_from
        if starts and (old.effective_to is None or old.effective_to > starts):
            old.effective_to = starts
            await session.execute(
                update(TaxRule)
                .where(
                    TaxRule.legal_document_id == old_id,
                    (TaxRule.effective_from.is_(None)) | (TaxRule.effective_from < starts),
                    (TaxRule.effective_to.is_(None)) | (TaxRule.effective_to > starts),
                )
                .values(effective_to=starts)
            )
        if starts is None or starts <= date.today():
            old.status = "superseded"
            chunk_ids = list(await session.scalars(select(LegalChunk.id).where(LegalChunk.document_id == old_id)))
            await invalidate_citations(session, chunk_ids)
            await session.execute(update(TaxRule).where(TaxRule.legal_document_id == old_id).values(is_active=False))
            await session.execute(
                update(LegalChunk).where(LegalChunk.document_id == old_id).values(status="superseded")
            )
        # else: the old document stays in force until effective_to; the effectivity filter switches over.
        relation = await session.scalar(
            select(LegalDocumentRelation).where(
                LegalDocumentRelation.document_id == new_document.id,
                LegalDocumentRelation.related_document_id == old_id,
                LegalDocumentRelation.relation_type == "replaces",
            )
        )
        if relation is None:
            session.add(
                LegalDocumentRelation(
                    document_id=new_document.id,
                    related_document_id=old_id,
                    relation_type="replaces",
                    effective_from=starts,
                )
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
    if document.status in {"superseded", "failed", "pending", "expired"}:
        return document.status
    if document.effective_from and on < document.effective_from:
        return "not_yet_effective"
    if document.effective_to and on >= document.effective_to:
        return "expired"
    return "active"
