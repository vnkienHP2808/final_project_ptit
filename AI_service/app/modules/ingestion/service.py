"""Document status/validity use cases and the shared file-type check (writes live in admin_service)."""

from pathlib import PurePosixPath

from app.modules.ingestion.extract import SUPPORTED
from app.modules.ingestion.ports import DocumentRegistry, ObjectStorage
from app.shared.errors import InvalidInput, NotFound


def check_file_type(filename: str) -> None:
    if PurePosixPath(filename).suffix.lower() not in SUPPORTED:
        raise InvalidInput(f"Unsupported file type; expected one of {sorted(SUPPORTED)}")


class DocumentService:
    def __init__(self, registry: DocumentRegistry, storage: ObjectStorage) -> None:
        self.registry = registry
        self.storage = storage

    async def status(self, document_id: str) -> dict:
        result = await self.registry.status(document_id)
        if result is None:
            raise NotFound("Document not found")
        return result

    async def validity(self, document_id: str) -> dict:
        result = await self.registry.validity(document_id)
        if result is None:
            raise NotFound("Document not found")
        return result
