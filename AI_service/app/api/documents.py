from datetime import date
from pathlib import PurePosixPath
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import DocumentIngestRequest, DocumentJobCreated
from app.db import get_session
from app.models.ai_tables import LegalDocument
from app.redis_client import redis_dependency
from app.repositories import legal as legal_repo
from app.services.ingestion.extract import SUPPORTED
from app.services.jobs import create_job

router = APIRouter(prefix="/ai/documents", tags=["documents"])


async def _register(session: AsyncSession, redis: Redis, request: DocumentIngestRequest) -> DocumentJobCreated:
    if PurePosixPath(request.minio_key).suffix.lower() not in SUPPORTED:
        raise HTTPException(422, f"Unsupported file type; expected one of {sorted(SUPPORTED)}")
    document_id = str(request.document_id or uuid4())
    document = await legal_repo.get_document(session, document_id)
    fields = request.model_dump(exclude={"document_id", "replaces"})
    if document is None:
        document = LegalDocument(id=document_id, status="pending", **fields)
        session.add(document)
    else:
        # Re-ingestion (new file or corrected metadata): the current chunks stay searchable until the pipeline
        # commits the new ones, so the status is left untouched here.
        document.error = None
    await session.flush()
    job = await create_job(
        session,
        redis,
        "document_ingestion",
        {
            "document_id": document_id,
            "replaces": request.replaces,
            "metadata": request.model_dump(mode="json", exclude={"document_id", "replaces"}),
        },
    )
    return DocumentJobCreated(document_id=document_id, job_id=job.id)


@router.post("", response_model=DocumentJobCreated)
async def ingest_document(
    request: DocumentIngestRequest,
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(redis_dependency),
) -> DocumentJobCreated:
    return await _register(session, redis, request)


@router.post("/upload", response_model=DocumentJobCreated)
async def upload_document(
    file: UploadFile = File(...),
    document_number: str = Form(...),
    title: str = Form(...),
    document_type: str = Form("thong_tu"),
    issuer: str | None = Form(None),
    effective_from: date | None = Form(None),
    effective_to: date | None = Form(None),
    source_type: str = Form("legal"),
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(redis_dependency),
) -> DocumentJobCreated:
    """Convenience endpoint for demos and admin tools: store the file in MinIO, then ingest it."""
    import asyncio
    import io

    from app.config import get_settings
    from app.storage import ensure_bucket, get_minio

    filename = PurePosixPath(file.filename or "document").name
    if PurePosixPath(filename).suffix.lower() not in SUPPORTED:
        raise HTTPException(422, f"Unsupported file type; expected one of {sorted(SUPPORTED)}")
    content = await file.read()
    key = f"legal/{uuid4()}/{filename}"
    await ensure_bucket()
    await asyncio.to_thread(get_minio().put_object, get_settings().minio_bucket, key, io.BytesIO(content), len(content))
    request = DocumentIngestRequest(
        minio_key=key,
        document_number=document_number,
        title=title,
        document_type=document_type,
        issuer=issuer,
        effective_from=effective_from,
        effective_to=effective_to,
        source_type="user_guide" if source_type == "user_guide" else "legal",
    )
    return await _register(session, redis, request)


@router.get("/{document_id}/status")
async def document_status(document_id: UUID, session: AsyncSession = Depends(get_session)) -> dict:
    document = await legal_repo.get_document(session, str(document_id))
    if document is None:
        raise HTTPException(404, "Document not found")
    return {
        "document_id": document.id,
        "status": document.status,
        "chunk_count": document.chunk_count,
        "tax_types": document.tax_types,
        "error": document.error,
    }


@router.get("/{document_id}/validity")
async def document_validity(document_id: UUID, session: AsyncSession = Depends(get_session)) -> dict:
    document = await legal_repo.get_document(session, str(document_id))
    if document is None:
        raise HTTPException(404, "Document not found")
    return {
        "document_id": document.id,
        "document_number": document.document_number,
        "status": legal_repo.validity_status(document, date.today()),
        "effective_from": document.effective_from,
        "effective_to": document.effective_to,
        "superseded_by": await legal_repo.superseded_by(session, str(document_id)),
    }
