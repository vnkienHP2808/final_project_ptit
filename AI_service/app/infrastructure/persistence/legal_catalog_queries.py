"""Read models for the reviewer UI (spec 5.1): documents, versions with their diff, chunks with replacements."""

from datetime import date

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.legal_repository import ended_by, validity_status
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation, LegalDocumentVersion
from app.modules.ingestion.domain.lifecycle import CHUNK_STATUSES, PENDING_VERSION_STATUSES, diff_versions

NO_DIFF = {"added": [], "removed": [], "changed": []}


def like_pattern(text: str) -> str:
    """ILIKE pattern in which % and _ typed by the reviewer are literal."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def under_path(path: str):
    return or_(
        LegalChunk.structure_path == path,
        LegalChunk.structure_path.startswith(path + " >", autoescape=True),
        LegalChunk.structure_path.startswith(path + " (phần ", autoescape=True),
    )


def path_matches(path: str, prefixes: list[str]) -> bool:
    return any(path == p or path.startswith(p + " >") or path.startswith(p + " (phần ") for p in prefixes)


def _ended(kind: str, on: date):
    """An incoming relation of this kind is in force on `on` (the document it targets is ended by it)."""
    return exists().where(
        LegalDocumentRelation.related_document_id == LegalDocument.id,
        LegalDocumentRelation.relation_type == kind,
        LegalDocumentRelation.effective_from <= on,
    )


def computed_status(status: str, on: date):
    """SQL for lifecycle.effective_status == status; replaced/repealed documents stay `active` in storage."""
    active = LegalDocument.status == "active"
    replaced, repealed = _ended("replaces", on), _ended("repeals", on)
    past_end = and_(LegalDocument.effective_to.is_not(None), LegalDocument.effective_to <= on)
    future = and_(LegalDocument.effective_from.is_not(None), LegalDocument.effective_from > on)
    if status == "not_yet_effective":
        return and_(active, future)
    if status == "superseded":
        return or_(LegalDocument.status == "superseded", and_(active, ~future, replaced))
    if status == "expired":
        return or_(LegalDocument.status == "expired", and_(active, ~future, ~replaced, or_(repealed, past_end)))
    if status == "active":
        return and_(active, ~future, ~replaced, ~repealed, ~past_end)
    return LegalDocument.status == status


def document_summary(document: LegalDocument, pending: LegalDocumentVersion | None,
                     ended: str | None = None) -> dict:
    return {
        "document_id": document.id,
        "document_number": document.document_number,
        "title": document.title,
        "document_type": document.document_type,
        "issuer": document.issuer,
        "issued_date": document.issued_date,
        "effective_from": document.effective_from,
        "effective_to": document.effective_to,
        "status": document.status,
        "effective_status": validity_status(document, date.today(), ended),
        "tax_types": list(document.tax_types or []),
        "chunk_count": document.chunk_count,
        "active_version_id": document.active_version_id,
        "pending_version": None if pending is None else {
            "version_id": pending.id, "version_no": pending.version_no, "review_status": pending.review_status,
        },
        "updated_at": document.updated_at,
    }


def version_view(version: LegalDocumentVersion) -> dict:
    return {
        "version_id": version.id,
        "version_no": version.version_no,
        "review_status": version.review_status,
        "file_hash": version.file_hash,
        "minio_key": version.minio_key,
        "uploaded_by": version.uploaded_by,
        "created_at": version.created_at,
        "published_at": version.published_at,
        "published_by": version.published_by,
        "ingest_report": dict(version.ingest_report or {}),
        "pending_relations": list(version.pending_relations or []),
    }


def relation_view(relation: LegalDocumentRelation, other: LegalDocument) -> dict:
    return {
        "relation_id": relation.id,
        "relation_type": relation.relation_type,
        "document_id": other.id,
        "document_number": other.document_number,
        "title": other.title,
        "status": other.status,
        "effective_from": relation.effective_from,
        "affected_paths": list(relation.affected_paths or []),
        "note": relation.note,
    }


def chunk_view(chunk: LegalChunk, document: LegalDocument, incoming: list[dict]) -> dict:
    newer_version = (
        document.active_version_id
        if chunk.status in ("superseded", "archived") and document.active_version_id
        and chunk.document_version_id != document.active_version_id
        else None
    )
    by_documents = [
        relation for relation in incoming
        if relation["relation_type"] in ("replaces", "repeals")
        or path_matches(chunk.structure_path, relation["affected_paths"])
    ]
    return {
        "chunk_id": chunk.id,
        "document_version_id": chunk.document_version_id,
        "structure_path": chunk.structure_path,
        "level": chunk.level,
        "order_no": chunk.order_no,
        "status": chunk.status,
        "effective_from": chunk.effective_from,
        "effective_to": chunk.effective_to,
        "tax_types": list(chunk.tax_types or []),
        "token_count": chunk.token_count,
        "content": chunk.content,
        "replaced_by": {"version_id": newer_version, "documents": by_documents}
        if newer_version or by_documents else None,
    }


async def _pending(session: AsyncSession, document_ids: list[str]) -> dict[str, LegalDocumentVersion]:
    if not document_ids:
        return {}
    versions = await session.scalars(
        select(LegalDocumentVersion).where(LegalDocumentVersion.document_id.in_(document_ids),
                                           LegalDocumentVersion.review_status.in_(PENDING_VERSION_STATUSES))
    )
    return {version.document_id: version for version in versions}


async def _relations(session: AsyncSession, document_id: str) -> dict[str, list[dict]]:
    outgoing = (await session.execute(
        select(LegalDocumentRelation, LegalDocument)
        .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.related_document_id)
        .where(LegalDocumentRelation.document_id == document_id)
        .order_by(LegalDocumentRelation.effective_from, LegalDocumentRelation.id)
    )).all()
    incoming = (await session.execute(
        select(LegalDocumentRelation, LegalDocument)
        .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.document_id)
        .where(LegalDocumentRelation.related_document_id == document_id)
        .order_by(LegalDocumentRelation.effective_from, LegalDocumentRelation.id)
    )).all()
    return {"outgoing": [relation_view(r, d) for r, d in outgoing],
            "incoming": [relation_view(r, d) for r, d in incoming]}


async def list_documents(session: AsyncSession, *, q=None, tax_type=None, status=None, document_type=None,
                         as_of: date | None = None, offset: int = 0, limit: int = 20) -> tuple[list[dict], int]:
    conditions = []
    if q and q.strip():
        pattern = like_pattern(q.strip())
        conditions.append(or_(LegalDocument.document_number.ilike(pattern, escape="\\"),
                              LegalDocument.title.ilike(pattern, escape="\\")))
    if tax_type:
        conditions.append(LegalDocument.tax_types.contains([tax_type]))
    if status:
        conditions.append(computed_status(status, date.today()))
    if document_type:
        conditions.append(LegalDocument.document_type == document_type)
    if as_of is not None:  # same validity as chat retrieval (chunk_repository.validity_filters, unchanged)
        conditions += [
            LegalDocument.status == "active",
            or_(LegalDocument.effective_from.is_(None), LegalDocument.effective_from <= as_of),
            or_(LegalDocument.effective_to.is_(None), LegalDocument.effective_to > as_of),
        ]
    total = await session.scalar(select(func.count()).select_from(LegalDocument).where(*conditions))
    documents = list(await session.scalars(
        select(LegalDocument).where(*conditions).order_by(LegalDocument.document_number, LegalDocument.id)
        .offset(offset).limit(limit)
    ))
    pending = await _pending(session, [d.id for d in documents])
    ended = await ended_by(session, [d.id for d in documents], date.today())
    return [document_summary(d, pending.get(d.id), ended.get(d.id)) for d in documents], total


async def document_detail(session: AsyncSession, document_id: str) -> dict | None:
    document = await session.get(LegalDocument, document_id)
    if document is None:
        return None
    versions = list(await session.scalars(
        select(LegalDocumentVersion).where(LegalDocumentVersion.document_id == document_id)
        .order_by(LegalDocumentVersion.version_no.desc())
    ))
    pending = next((v for v in versions if v.review_status in PENDING_VERSION_STATUSES), None)
    counts = dict((await session.execute(
        select(LegalChunk.status, func.count()).where(LegalChunk.document_id == document_id).group_by(LegalChunk.status)
    )).all())
    ended = await ended_by(session, [document_id], date.today())
    return {
        **document_summary(document, pending, ended.get(document_id)),
        "error": document.error,
        "uploaded_by": document.uploaded_by,
        "created_at": document.created_at,
        "versions": [version_view(v) for v in versions],
        "relations": await _relations(session, document_id),
        "chunk_counts": {status: counts.get(status, 0) for status in CHUNK_STATUSES},
    }


async def _leaves(session: AsyncSession, version_id: str) -> list[tuple[str, str]]:
    rows = await session.execute(
        select(LegalChunk.structure_path, LegalChunk.content).where(
            LegalChunk.document_version_id == version_id, LegalChunk.level != "dieu")
    )
    return [(path, content) for path, content in rows]


async def version_preview(session: AsyncSession, document_id: str, version_id: str, offset: int,
                          limit: int) -> dict | None:
    version = await session.get(LegalDocumentVersion, version_id)
    if version is None or version.document_id != document_id:
        return None
    document = await session.get(LegalDocument, document_id)
    in_version = LegalChunk.document_version_id == version_id
    total = await session.scalar(select(func.count()).select_from(LegalChunk).where(in_version))
    chunks = list(await session.scalars(
        select(LegalChunk).where(in_version).order_by(LegalChunk.order_no, LegalChunk.id).offset(offset).limit(limit)
    ))
    against = document.active_version_id
    if against == version_id:
        diff = dict(NO_DIFF)
    else:
        diff = diff_versions(await _leaves(session, against) if against else [], await _leaves(session, version_id))
    return {
        "document_id": document_id,
        "version_id": version_id,
        "version_no": version.version_no,
        "review_status": version.review_status,
        "ingest_report": dict(version.ingest_report or {}),
        "pending_relations": list(version.pending_relations or []),
        "against_version_id": against,
        "diff": diff,
        "structure": {"items": [chunk_view(c, document, []) for c in chunks], "total": total},
    }


async def list_chunks(session: AsyncSession, document_id: str, *, structure_path=None, status=None, version_id=None,
                      chunk_id=None, offset: int = 0, limit: int = 50) -> tuple[list[dict], int] | None:
    document = await session.get(LegalDocument, document_id)
    if document is None:
        return None
    conditions = [LegalChunk.document_id == document_id]
    if structure_path:
        conditions.append(under_path(structure_path))
    if status:
        conditions.append(LegalChunk.status == status)
    if version_id:
        conditions.append(LegalChunk.document_version_id == version_id)
    if chunk_id:
        conditions.append(LegalChunk.id == chunk_id)
    total = await session.scalar(select(func.count()).select_from(LegalChunk).where(*conditions))
    chunks = list(await session.scalars(
        select(LegalChunk).where(*conditions).order_by(LegalChunk.order_no, LegalChunk.id).offset(offset).limit(limit)
    ))
    incoming = (await _relations(session, document_id))["incoming"]
    return [chunk_view(c, document, incoming) for c in chunks], total
