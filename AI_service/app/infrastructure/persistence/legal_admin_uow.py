"""SQLAlchemy unit of work for the legal corpus admin use cases (spec 5.2, 6)."""

from collections import defaultdict
from datetime import date

from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.infrastructure.messaging.jobs import create_job
from app.infrastructure.persistence import legal_audit_repository as audit_repo
from app.infrastructure.persistence import legal_catalog_queries as queries
from app.infrastructure.persistence import legal_repository as legal_repo
from app.infrastructure.persistence.legal_repository import ADMIN_LOCK_KEY
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation, LegalDocumentVersion
from app.modules.ingestion.domain.lifecycle import DATE_FIELDS, PENDING_VERSION_STATUSES, SNAPSHOT_FIELDS, as_date
from app.modules.ingestion.domain.relations import RelationTarget
from app.modules.ingestion.ports import Actor, DocumentState, VersionState
from app.shared.errors import Conflict

# ADMIN_LOCK_KEY (imported above) is the transaction lock every reviewer write takes before the document lock.
PENDING_CONSTRAINTS = ("uq_legal_versions_one_pending", "uq_legal_versions_number")
FILE_CONSTRAINT = "uq_legal_versions_file_hash"


def document_state(document: LegalDocument) -> DocumentState:
    return DocumentState(
        id=document.id,
        status=document.status,
        active_version_id=document.active_version_id,
        document_number=document.document_number,
        effective_from=document.effective_from,
        effective_to=document.effective_to,
        tax_types=list(document.tax_types or []),
        metadata={**legal_repo.document_snapshot(document), "tax_types": list(document.tax_types or [])},
    )


def version_state(version: LegalDocumentVersion) -> VersionState:
    return VersionState(
        id=version.id,
        document_id=version.document_id,
        version_no=version.version_no,
        review_status=version.review_status,
        minio_key=version.minio_key,
        metadata_snapshot=dict(version.metadata_snapshot or {}),
        pending_relations=list(version.pending_relations or []),
        ingest_report=dict(version.ingest_report or {}),
        created_at=version.created_at,
    )


def relation_target(document: LegalDocument) -> RelationTarget:
    return RelationTarget(document.id, document.document_number, document.title, document.status,
                          document.effective_from)


def path_condition(path: str):
    return or_(
        LegalChunk.structure_path == path,
        LegalChunk.structure_path.startswith(path + " >", autoescape=True),
        LegalChunk.structure_path.startswith(path + " (phần ", autoescape=True),
    )


class SqlAlchemyLegalAdminUnitOfWork:
    def __init__(self, session_factory, redis) -> None:
        self.session_factory = session_factory
        self.redis = redis

    async def __aenter__(self):
        self.session = self.session_factory()
        await self.session.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        await self.session.__aexit__(exc_type, exc_value, traceback)

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()

    async def lock_document(self, document_id: str) -> DocumentState | None:
        await self.session.execute(select(func.pg_advisory_xact_lock(ADMIN_LOCK_KEY)))
        # Same key as legal_repository.replace_chunks: a CLI re-ingest of this document waits as well.
        await self.session.execute(select(func.pg_advisory_xact_lock(func.hashtext(document_id))))
        document = await self.session.scalar(
            select(LegalDocument)
            .where(LegalDocument.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return document_state(document) if document is not None else None

    async def pending_version(self, document_id: str) -> VersionState | None:
        version = await self.session.scalar(
            select(LegalDocumentVersion)
            .where(LegalDocumentVersion.document_id == document_id,
                   LegalDocumentVersion.review_status.in_(PENDING_VERSION_STATUSES))
            .execution_options(populate_existing=True)
        )
        return version_state(version) if version is not None else None

    async def find_file(self, file_hash: str) -> tuple[str, str] | None:
        row = (
            await self.session.execute(
                select(LegalDocumentVersion.document_id, LegalDocumentVersion.id)
                .where(LegalDocumentVersion.file_hash == file_hash,
                       LegalDocumentVersion.review_status.not_in(("rejected", "failed")))
                .limit(1)
            )
        ).first()
        return (row[0], row[1]) if row is not None else None

    async def relation_targets(self, ids: list[str]) -> dict[str, RelationTarget]:
        if not ids:
            return {}
        documents = await self.session.scalars(select(LegalDocument).where(LegalDocument.id.in_(ids)))
        return {document.id: relation_target(document) for document in documents}

    async def targets_by_number(self, number: str) -> list[RelationTarget]:
        documents = await self.session.scalars(
            select(LegalDocument).where(LegalDocument.document_number == number.strip()).order_by(LegalDocument.id)
        )
        return [relation_target(document) for document in documents]

    async def unmatched_paths(self, document_id: str, paths: list[str]) -> list[str]:
        missing = []
        for path in paths:
            found = await self.session.scalar(
                select(exists().where(LegalChunk.document_id == document_id, LegalChunk.status == "active",
                                      path_condition(path)))
            )
            if not found:
                missing.append(path)
        return missing

    async def replaces_edges(self) -> set[tuple[str, str]]:
        rows = await self.session.execute(
            select(LegalDocumentRelation.document_id, LegalDocumentRelation.related_document_id).where(
                LegalDocumentRelation.relation_type == "replaces"
            )
        )
        return {(source, target) for source, target in rows}

    async def create_document(self, document_id: str, snapshot: dict, minio_key: str, uploaded_by: int) -> None:
        fields = {
            name: as_date(snapshot[name]) if name in DATE_FIELDS else snapshot[name]
            for name in SNAPSHOT_FIELDS
            if name in snapshot
        }
        fields.setdefault("source_type", "legal")
        self.session.add(
            LegalDocument(id=document_id, status="pending", minio_key=minio_key, uploaded_by=uploaded_by,
                          tax_types=list(snapshot.get("tax_types") or []), **fields)
        )
        await self.session.flush()  # before the version row that references it

    async def set_document_status(self, document_id: str, status: str) -> None:
        document = await self.session.get(LegalDocument, document_id)
        document.status = status

    async def create_version(self, document_id, minio_key, file_hash, snapshot, relations, uploaded_by) -> VersionState:
        last = await self.session.scalar(
            select(func.max(LegalDocumentVersion.version_no)).where(LegalDocumentVersion.document_id == document_id)
        )
        version = LegalDocumentVersion(
            document_id=document_id,
            version_no=(last or 0) + 1,
            review_status="ingesting",
            minio_key=minio_key,
            file_hash=file_hash,
            metadata_snapshot=snapshot,
            pending_relations=relations,
            ingest_report={},
            uploaded_by=uploaded_by,
        )
        self.session.add(version)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            if FILE_CONSTRAINT in str(exc.orig):  # a concurrent upload of the same file won the race
                raise Conflict("This file is already stored", code="duplicate_file") from exc
            if any(name in str(exc.orig) for name in PENDING_CONSTRAINTS):
                raise Conflict("The document already has a version waiting for review",
                               code="pending_version_exists") from exc
            raise
        return version_state(version)

    async def add_audit(self, actor: Actor, action, document_id, version_id, before, after, reason) -> None:
        await audit_repo.add_audit(
            self.session, actor_id=actor.user_id, actor_roles=actor.roles, action=action, document_id=document_id,
            version_id=version_id, before=before, after=after, reason=reason,
        )

    async def enqueue_ingestion(self, document_id: str, version_id: str, created_by: int) -> str:
        job = await create_job(
            self.session, self.redis, "document_ingestion",
            {"document_id": document_id, "version_id": version_id, "mode": "stage"}, created_by=created_by,
        )
        return job.id

    async def mark_version_failed(self, version_id: str, code: str) -> None:
        await legal_repo.mark_version_failed(self.session, version_id, code)

    async def get_version(self, document_id: str, version_id: str) -> VersionState | None:
        version = await self.session.get(LegalDocumentVersion, version_id, populate_existing=True)
        if version is None or version.document_id != document_id:
            return None
        return version_state(version)

    async def activate_version(self, document_id, version_id, actor_id, from_statuses) -> int:
        return await legal_repo.activate_version(self.session, document_id, version_id, actor_id, from_statuses)

    async def apply_relations(self, document_id: str, relations: list[dict]) -> list[str]:
        document = await self.session.get(LegalDocument, document_id)
        return await legal_repo.apply_relations(self.session, document, relations)

    async def set_version_review(self, version_id: str, status: str) -> None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        version.review_status = status

    async def delete_staged_chunks(self, version_id: str) -> int:
        return await legal_repo.delete_staged_chunks(self.session, version_id)

    async def has_published_version(self, document_id: str) -> bool:
        return bool(await self.session.scalar(select(exists().where(
            LegalDocumentVersion.document_id == document_id, LegalDocumentVersion.review_status == "published"))))

    async def delete_document(self, document_id: str) -> list[str]:
        """Only for never-published documents: their chunks are staged and were never cited."""
        keys = list(await self.session.scalars(
            select(LegalDocumentVersion.minio_key).where(LegalDocumentVersion.document_id == document_id)))
        await self.session.execute(
            delete(LegalChunk).where(LegalChunk.document_id == document_id, LegalChunk.parent_chunk_id.is_not(None)))
        await self.session.execute(delete(LegalChunk).where(LegalChunk.document_id == document_id))
        await self.session.execute(delete(LegalDocumentVersion).where(LegalDocumentVersion.document_id == document_id))
        await self.session.execute(delete(LegalDocument).where(LegalDocument.id == document_id))
        return list(dict.fromkeys(keys))

    async def chunk_dates(self, version_id: str, status: str = "active") -> list[tuple[str, date | None, date | None]]:
        rows = await self.session.execute(
            select(LegalChunk.id, LegalChunk.effective_from, LegalChunk.effective_to).where(
                LegalChunk.document_version_id == version_id, LegalChunk.status == status))
        return [(chunk_id, starts, ends) for chunk_id, starts, ends in rows]

    async def set_chunk_dates(self, updates: dict[str, tuple[date | None, date | None]]) -> None:
        groups: dict[tuple[date | None, date | None], list[str]] = defaultdict(list)
        for chunk_id, window in updates.items():
            groups[window].append(chunk_id)
        for (starts, ends), ids in groups.items():
            await self.session.execute(
                update(LegalChunk).where(LegalChunk.id.in_(ids)).values(effective_from=starts, effective_to=ends))
        # Answers checked against the old validity go back to review (same rule as the corpus metadata sync).
        await legal_repo.invalidate_citations(self.session, list(updates))

    async def set_chunk_tax_types(self, version_id: str, tax_types: list[str], status: str = "active") -> None:
        await self.session.execute(
            update(LegalChunk)
            .where(LegalChunk.document_version_id == version_id, LegalChunk.status == status)
            .values(tax_types=list(tax_types)))

    async def update_document_metadata(self, document_id: str, changes: dict) -> None:
        document = await self.session.get(LegalDocument, document_id)
        for name, value in changes.items():
            setattr(document, name, as_date(value) if name in DATE_FIELDS else value)

    async def update_version_snapshot(self, version_id: str, changes: dict) -> None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        version.metadata_snapshot = {**(version.metadata_snapshot or {}), **changes}

    async def set_pending_relations(self, version_id: str, relations: list[dict]) -> None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        version.pending_relations = relations

    async def outgoing_relations(self, document_id: str) -> list[dict]:
        relations = await self.session.scalars(
            select(LegalDocumentRelation).where(LegalDocumentRelation.document_id == document_id))
        return [
            {"target_document_id": r.related_document_id, "relation_type": r.relation_type,
             "effective_from": r.effective_from.isoformat() if r.effective_from else None,
             "affected_paths": list(r.affected_paths or []), "note": r.note}
            for r in relations
        ]

    async def remove_outgoing_relations(self, document_id: str) -> None:
        await self.session.execute(
            delete(LegalDocumentRelation).where(LegalDocumentRelation.document_id == document_id))

    async def list_documents(self, **filters) -> tuple[list[dict], int]:
        return await queries.list_documents(self.session, **filters)

    async def document_detail(self, document_id: str) -> dict | None:
        return await queries.document_detail(self.session, document_id)

    async def version_preview(self, document_id: str, version_id: str, offset: int, limit: int) -> dict | None:
        return await queries.version_preview(self.session, document_id, version_id, offset, limit)

    async def list_chunks(self, document_id: str, **filters) -> tuple[list[dict], int] | None:
        return await queries.list_chunks(self.session, document_id, **filters)

    async def reading_view(self, document_id: str, version_id: str | None, chunk_id: str | None) -> dict | None:
        return await queries.reading_view(self.session, document_id, version_id, chunk_id)

    async def version_file(self, document_id: str, version_id: str) -> str | None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        return version.minio_key if version is not None and version.document_id == document_id else None

    async def list_audit(self, **filters) -> tuple[list[dict], int]:
        return await audit_repo.list_audit(self.session, **filters)
