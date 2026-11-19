"""SQLAlchemy transaction and document/chunk mapping for ingestion."""

from datetime import date

from app.infrastructure.persistence import legal_repository as legal_repo
from app.infrastructure.persistence.models import LegalChunk, LegalDocumentVersion
from app.modules.ingestion.ports import DocumentRecord, VersionRecord

METADATA_FIELDS = {
    "document_number",
    "title",
    "document_type",
    "issuer",
    "issued_date",
    "effective_from",
    "effective_to",
    "source_type",
    "minio_key",
    "uploaded_by",
}


class SqlAlchemyIngestionUnitOfWork:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def __aenter__(self):
        self.session = self.session_factory()
        await self.session.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        await self.session.__aexit__(exc_type, exc_value, traceback)

    async def get(self, document_id) -> DocumentRecord | None:
        document = await legal_repo.get_document(self.session, document_id)
        return DocumentRecord(document.id, document.title, document.minio_key) if document else None

    async def apply_metadata(self, document_id, metadata) -> DocumentRecord:
        document = await legal_repo.get_document(self.session, document_id)
        for key, value in metadata.items():
            if key in {"issued_date", "effective_from", "effective_to"} and isinstance(value, str):
                value = date.fromisoformat(value)
            if key in METADATA_FIELDS:
                setattr(document, key, value)
        return DocumentRecord(document.id, document.title, document.minio_key)

    @staticmethod
    def _rows(document_id, drafts, tax_types, vectors, embedding_model) -> list[LegalChunk]:
        return [
            LegalChunk(
                id=draft.key,
                document_id=document_id,
                parent_chunk_id=draft.parent_key,
                structure_path=draft.structure_path,
                level=draft.level,
                order_no=draft.order_no,
                content=draft.content,
                token_count=draft.token_count,
                tax_types=tax_types,
                embedding=vectors.get(draft.key),
                embedding_model=embedding_model if draft.key in vectors else None,
                status="active",
            )
            for draft in drafts
        ]

    async def replace_chunks(self, document_id, drafts, tax_types, vectors, embedding_model, outline=None) -> None:
        rows = self._rows(document_id, drafts, tax_types, vectors, embedding_model)
        await legal_repo.replace_chunks(self.session, document_id, rows, outline=outline)

    async def activate(self, document_id, tax_types, count) -> None:
        document = await legal_repo.get_document(self.session, document_id)
        document.status = "active"
        document.tax_types = tax_types
        document.chunk_count = count
        document.error = None

    async def supersede(self, document_id, replaces) -> list[str]:
        document = await legal_repo.get_document(self.session, document_id)
        return await legal_repo.supersede(self.session, document, replaces)

    async def mark_failed(self, document_id, code) -> None:
        document = await legal_repo.get_document(self.session, document_id)
        if document is not None:
            if document.status != "active":
                document.status = "failed"
            document.error = code

    async def get_version(self, version_id) -> VersionRecord | None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        if version is None:
            return None
        return VersionRecord(version.id, version.document_id, version.minio_key, version.review_status,
                             dict(version.metadata_snapshot or {}))

    async def stage_chunks(self, version_id, document_id, drafts, tax_types, vectors, embedding_model) -> bool:
        rows = self._rows(document_id, drafts, tax_types, vectors, embedding_model)
        return await legal_repo.stage_chunks(self.session, version_id, rows)

    async def finish_staging(self, version_id, report, outline=None) -> bool:
        return await legal_repo.finish_staging(self.session, version_id, report, outline=outline)

    async def mark_version_failed(self, version_id, code) -> None:
        await legal_repo.mark_version_failed(self.session, version_id, code)

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
