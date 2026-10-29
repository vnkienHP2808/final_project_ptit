"""Document status/validity adapter for PostgreSQL."""

from datetime import date

from app.infrastructure.persistence import legal_repository as legal_repo


class SqlAlchemyDocumentRegistry:
    def __init__(self, session, redis) -> None:
        self.session = session
        self.redis = redis

    async def status(self, document_id) -> dict | None:
        document = await legal_repo.get_document(self.session, document_id)
        if document is None:
            return None
        return {
            "document_id": document.id,
            "status": document.status,
            "chunk_count": document.chunk_count,
            "tax_types": document.tax_types,
            "error": document.error,
        }

    async def validity(self, document_id) -> dict | None:
        document = await legal_repo.get_document(self.session, document_id)
        if document is None:
            return None
        return {
            "document_id": document.id,
            "document_number": document.document_number,
            "status": legal_repo.validity_status(
                document,
                date.today(),
                (await legal_repo.ended_by(self.session, [document_id], date.today())).get(document_id),
            ),
            "effective_from": document.effective_from,
            "effective_to": document.effective_to,
            "superseded_by": await legal_repo.superseded_by(self.session, document_id),
        }
