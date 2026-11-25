import hashlib
import json
from datetime import date

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.infrastructure.persistence.models import (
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
    utcnow,
)
from app.modules.ingestion.domain.lifecycle import (
    DATE_FIELDS,
    HIDDEN_DOCUMENT_STATUSES,
    SNAPSHOT_FIELDS,
    as_date,
    document_status_after_ingestion,
    effective_status,
)

# Every reviewer write takes this transaction lock before the document lock: relation checks read other documents
# (cycles, targets) and one fixed lock order cannot deadlock. Publish-mode ingestion (CLI catalog) takes it too.
# Defined here (not in legal_admin_uow, which imports this module) and re-exported there.
ADMIN_LOCK_KEY = 2026102901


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


def document_snapshot(document: LegalDocument) -> dict:
    """Source metadata as stored with a version (dates as ISO strings); also part of the ingestion fingerprint."""
    return {
        name: value.isoformat() if isinstance(value, date) else value
        for name in SNAPSHOT_FIELDS
        for value in (getattr(document, name),)
    }


async def replace_chunks(session: AsyncSession, document_id: str, chunks: list[LegalChunk],
                         outline: dict | None = None) -> None:
    """Publish-mode ingestion (CLI catalog, legacy jobs): immutable versions; cited chunks are never deleted."""
    # Same order as a reviewer write (global admin lock, document lock, rows): a catalog document replacing
    # [A, B] while a reviewer publishes B must not deadlock on the old documents' rows (supersede runs after).
    await session.execute(select(func.pg_advisory_xact_lock(ADMIN_LOCK_KEY)))
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(document_id))))
    document = await session.get(LegalDocument, document_id)
    if document is None:
        raise ValueError("Document does not exist")
    snapshot = document_snapshot(document)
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
    # Compare with the last published version only: a reviewer's draft (no content_hash) is not what chat reads.
    previous = await session.scalar(
        select(LegalDocumentVersion)
        .where(LegalDocumentVersion.document_id == document_id, LegalDocumentVersion.review_status == "published")
        .order_by(LegalDocumentVersion.version_no.desc())
        .limit(1)
    )
    if previous is not None and previous.content_hash == fingerprint:
        return
    last_number = await session.scalar(
        select(func.max(LegalDocumentVersion.version_no)).where(LegalDocumentVersion.document_id == document_id)
    )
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
        version_no=(last_number or 0) + 1,
        content_hash=fingerprint,
        minio_key=document.minio_key,
        metadata_snapshot=snapshot,
        review_status="published",
        published_at=utcnow(),
        uploaded_by=document.uploaded_by,
        outline=outline or {},
    )
    session.add(version)
    await session.flush()
    document.active_version_id = version.id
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


async def delete_staged_chunks(session: AsyncSession, version_id: str) -> int:
    """Staged chunks were never published, so never cited: they can be removed (children before parents)."""
    staged = (LegalChunk.document_version_id == version_id, LegalChunk.status == "staged")
    children = await session.execute(delete(LegalChunk).where(*staged, LegalChunk.parent_chunk_id.is_not(None)))
    parents = await session.execute(delete(LegalChunk).where(*staged))
    return children.rowcount + parents.rowcount


async def stage_chunks(session: AsyncSession, version_id: str, chunks: list[LegalChunk]) -> bool:
    """Spec 6.1 step 3: a draft's chunks are `staged` (chat reads only `active`); other versions are untouched.

    Returns False without writing when the version is no longer `ingesting` (rejected or failed meanwhile).
    """
    version = await session.get(LegalDocumentVersion, version_id, populate_existing=True)
    if version is None:
        raise ValueError("Version does not exist")
    if version.review_status != "ingesting":
        return False
    await delete_staged_chunks(session, version_id)  # a redelivered job replaces its own rows
    snapshot = version.metadata_snapshot or {}
    for chunk in chunks:
        chunk.document_version_id = version_id
        chunk.status = "staged"
        chunk.effective_from = as_date(snapshot.get("effective_from"))
        chunk.effective_to = as_date(snapshot.get("effective_to"))
    parents = [c for c in chunks if c.parent_chunk_id is None]
    children = [c for c in chunks if c.parent_chunk_id is not None]
    session.add_all(parents)
    await session.flush()
    session.add_all(children)
    await session.flush()
    return True


async def finish_staging(session: AsyncSession, version_id: str, report: dict, outline: dict | None = None) -> bool:
    """Only an `ingesting` version moves to `in_review`: a version the stale rule or a reviewer already closed
    must not be revived. The document row is locked first, the same order as the admin writes."""
    document_id = await session.scalar(
        select(LegalDocumentVersion.document_id).where(LegalDocumentVersion.id == version_id))
    if document_id is None:
        return False
    document = await session.scalar(
        select(LegalDocument).where(LegalDocument.id == document_id).with_for_update()
        .execution_options(populate_existing=True))
    version = await session.get(LegalDocumentVersion, version_id, populate_existing=True)
    if document is None or version.review_status != "ingesting":
        return False
    # A PATCH committed after stage_chunks copied the snapshot edited only the snapshot (the draft was still
    # `ingesting`): under the document lock, the snapshot read now is final, so the staged chunks follow it.
    snapshot = version.metadata_snapshot or {}
    values = {"effective_from": as_date(snapshot.get("effective_from")),
              "effective_to": as_date(snapshot.get("effective_to"))}
    if snapshot.get("tax_types"):
        values["tax_types"] = list(snapshot["tax_types"])
    await session.execute(
        update(LegalChunk)
        .where(LegalChunk.document_version_id == version_id, LegalChunk.status == "staged")
        .values(**values)
    )
    version.review_status = "in_review"
    version.ingest_report = report
    version.outline = outline or {}
    document.status = document_status_after_ingestion(document.status, True)
    document.error = None
    return True


async def mark_version_failed(session: AsyncSession, version_id: str, code: str) -> None:
    """Spec 6.1 step 4: the version fails; a new document fails with it; an active document is unchanged."""
    version = await session.get(LegalDocumentVersion, version_id)
    if version is None or version.review_status != "ingesting":
        return
    version.review_status = "failed"
    version.ingest_report = {**(version.ingest_report or {}), "error_code": code}
    document = await session.get(LegalDocument, version.document_id)
    if document is not None:
        status = document_status_after_ingestion(document.status, False)
        if status != document.status:  # only a never-published document fails with its draft
            document.status = status
            document.error = code


async def activate_version(
    session: AsyncSession, document_id: str, version_id: str, actor_id: int | None, from_statuses: tuple[str, ...]
) -> int:
    """Spec 6.2 steps 2-3 (publish: `staged` chunks) and 6.3 rollback (`superseded`/`archived` chunks).

    Stored chunks and vectors are reused: nothing is embedded again. Returns how many chunks became active; the
    caller refuses (rolls back) when that is zero.
    """
    document = await session.get(LegalDocument, document_id)
    version = await session.get(LegalDocumentVersion, version_id)
    old_ids = list(
        await session.scalars(
            select(LegalChunk.id).where(LegalChunk.document_id == document_id, LegalChunk.status == "active")
        )
    )
    await invalidate_citations(session, old_ids)
    if old_ids:
        await session.execute(update(LegalChunk).where(LegalChunk.id.in_(old_ids)).values(status="superseded"))
    if document.active_version_id:
        await session.execute(
            update(TaxRule).where(TaxRule.legal_version_id == document.active_version_id).values(is_active=False)
        )
    # The rules built on the version going live come back with it (a rollback restores the old version's rules).
    await session.execute(update(TaxRule).where(TaxRule.legal_version_id == version_id).values(is_active=True))
    activated = await session.execute(
        update(LegalChunk)
        .where(LegalChunk.document_version_id == version_id, LegalChunk.status.in_(from_statuses))
        .values(status="active")
    )
    snapshot = version.metadata_snapshot or {}
    for name in SNAPSHOT_FIELDS:
        if name in snapshot:
            setattr(document, name, as_date(snapshot[name]) if name in DATE_FIELDS else snapshot[name])
    tax_types = snapshot.get("tax_types") or (version.ingest_report or {}).get("tax_types")
    if tax_types:
        document.tax_types = list(tax_types)
    document.minio_key = version.minio_key
    document.chunk_count = await session.scalar(
        select(func.count())
        .select_from(LegalChunk)
        .where(LegalChunk.document_version_id == version_id, LegalChunk.status == "active", LegalChunk.level == "khoan")
    )
    document.active_version_id = version_id
    document.status = "active"
    document.error = None
    version.review_status = "published"
    version.published_at = utcnow()
    version.published_by = actor_id
    await reapply_incoming_relations(session, document)
    return activated.rowcount


async def reapply_incoming_relations(session: AsyncSession, document: LegalDocument) -> None:
    """A newly active version starts from its own snapshot dates; ends that other documents declared on this one
    (amends on paths, replaces/repeals on the whole document) still hold, so apply them again."""
    relations = await session.scalars(
        select(LegalDocumentRelation)
        .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.document_id)
        .where(LegalDocumentRelation.related_document_id == document.id,
               LegalDocument.status.not_in(HIDDEN_DOCUMENT_STATUSES))
        .order_by(LegalDocumentRelation.effective_from, LegalDocumentRelation.id)
    )
    for relation in list(relations):
        starts = relation.effective_from
        if starts is None or (document.effective_from and starts <= document.effective_from):
            continue
        if relation.relation_type == "amends":
            if relation.affected_paths:  # a path-less (legacy catalog) amends is kept but never applied to chunks
                await _end_chunks(session, document.id, starts, list(relation.affected_paths))
        else:
            if document.effective_to is None or document.effective_to > starts:
                document.effective_to = starts
            await _end_chunks(session, document.id, starts, None)


async def apply_relations(session: AsyncSession, document: LegalDocument, relations: list[dict]) -> list[str]:
    """Spec 6.2 step 4 under plan deviation 4. A replaced/repealed document keeps `status='active'` and its active
    chunks, and ends at the relation date (exclusive effective_to; only ever shortened, like the catalog's
    _derive_end_dates), so questions dated before that still find it with the unchanged retrieval query.
    "superseded"/"expired" is computed when reading. `amends` ends only the chunks under the affected paths."""
    related: list[str] = []
    for raw in relations:
        target = await session.get(LegalDocument, raw["target_document_id"], with_for_update=True)
        if target is None:
            continue
        kind = raw["relation_type"]
        starts = as_date(raw.get("effective_from")) or document.effective_from
        paths = list(raw.get("affected_paths") or [])
        if kind == "amends":
            if paths:  # never end the whole target for an amends without paths
                await _end_chunks(session, target.id, starts, paths)
        else:
            if target.effective_to is None or target.effective_to > starts:
                target.effective_to = starts
            await _end_chunks(session, target.id, starts, None)
            await session.execute(
                update(TaxRule)
                .where(
                    TaxRule.legal_document_id == target.id,
                    or_(TaxRule.effective_from.is_(None), TaxRule.effective_from < starts),
                    or_(TaxRule.effective_to.is_(None), TaxRule.effective_to > starts),
                )
                .values(effective_to=starts)
            )
        await _upsert_relation(session, document.id, target.id, kind, starts, paths, raw.get("note"))
        related.append(target.id)
    return related


async def _end_chunks(session: AsyncSession, document_id: str, starts: date, paths: list[str] | None) -> None:
    """`paths=None` ends the whole document (replaces/repeals); a path list ends only those subtrees. An empty list
    ends nothing: `or_()` of no clauses is dropped from WHERE and the UPDATE would end every active chunk."""
    if paths is not None and not paths:
        return
    conditions = [
        LegalChunk.document_id == document_id,
        LegalChunk.status == "active",
        or_(LegalChunk.effective_to.is_(None), LegalChunk.effective_to > starts),
        or_(LegalChunk.effective_from.is_(None), LegalChunk.effective_from < starts),
    ]
    if paths is not None:
        conditions.append(
            or_(
                *(
                    or_(
                        LegalChunk.structure_path == path,
                        LegalChunk.structure_path.startswith(path + " >", autoescape=True),
                        LegalChunk.structure_path.startswith(path + " (phần ", autoescape=True),
                    )
                    for path in paths
                )
            )
        )
    ids = list(await session.scalars(select(LegalChunk.id).where(*conditions)))
    if not ids:
        return
    await session.execute(update(LegalChunk).where(LegalChunk.id.in_(ids)).values(effective_to=starts))
    if starts <= date.today():
        # Same rule as supersede(): approved answers built on the old text go back to review once it ends.
        await invalidate_citations(session, ids)


async def _upsert_relation(session, source_id, target_id, kind, starts, paths, note) -> None:
    relation = await session.scalar(
        select(LegalDocumentRelation).where(
            LegalDocumentRelation.document_id == source_id,
            LegalDocumentRelation.related_document_id == target_id,
            LegalDocumentRelation.relation_type == kind,
        )
    )
    if relation is None:
        session.add(
            LegalDocumentRelation(document_id=source_id, related_document_id=target_id, relation_type=kind,
                                  effective_from=starts, affected_paths=paths, note=note)
        )
    else:
        relation.effective_from, relation.affected_paths, relation.note = starts, paths, note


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


def validity_status(document: LegalDocument, on: date, ended_by: str | None = None) -> str:
    """Effective status on a given day (lifecycle.effective_status). `ended_by` names an incoming replaces/repeals
    in force on that day: the admin keeps such documents `active` with an end date (plan deviation 4)."""
    return effective_status(document.status, document.effective_from, document.effective_to, on, ended_by)


async def ended_by(session: AsyncSession, document_ids: list[str], on: date) -> dict[str, str]:
    if not document_ids:
        return {}
    rows = await session.execute(
        select(LegalDocumentRelation.related_document_id, LegalDocumentRelation.relation_type).where(
            LegalDocumentRelation.related_document_id.in_(document_ids),
            LegalDocumentRelation.relation_type.in_(("replaces", "repeals")),
            LegalDocumentRelation.effective_from <= on,
        )
    )
    found: dict[str, str] = {}
    for target, kind in rows:
        if found.get(target) != "replaces":
            found[target] = kind
    return found
