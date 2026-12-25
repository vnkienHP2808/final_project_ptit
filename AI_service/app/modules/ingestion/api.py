"""Legal corpus endpoints (spec legal admin 5): reads for every authenticated user, writes for legal_write."""

import asyncio
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from pydantic import TypeAdapter, ValidationError

from app.auth import Principal, require_internal_jwt, require_policy
from app.bootstrap import get_document_service, get_legal_admin_service
from app.config import Settings, get_settings
from app.entrypoints.schemas import (
    AuditAction,
    AuditPage,
    ChunkStatus,
    DocumentIngestRequest,
    DocumentInspection,
    DocumentJobCreated,
    DocumentMetadataPatch,
    DocumentStatusFilter,
    LegalChunkPage,
    LegalDocumentDetail,
    LegalDocumentPage,
    LegalReading,
    LegalVersionPreview,
    MetadataUpdated,
    PublishRequest,
    ReasonRequest,
    RelationIn,
    RelationsUpdate,
    RelationsUpdated,
    RestoreRequest,
    VersionActionResult,
)
from app.modules.ingestion.admin_service import LegalAdminService
from app.modules.ingestion.domain.relations import RelationRequest
from app.modules.ingestion.inspect import inspect_document
from app.modules.ingestion.ports import Actor
from app.modules.ingestion.service import DocumentService
from app.shared.errors import InvalidInput

router = APIRouter(prefix="/ai/documents", tags=["documents"])
audit_router = APIRouter(prefix="/ai/admin", tags=["documents"])
READ = [Depends(require_policy("legal_read"))]
WRITE = [Depends(require_policy("legal_write"))]
RELATIONS = TypeAdapter(list[RelationIn])
TAX_TYPES = TypeAdapter(list[str])


def actor(principal: Principal) -> Actor:
    return Actor(principal.user_ref, principal.roles)  # legal_write is user-only: user_ref is set


def relation_requests(items: list[RelationIn] | None) -> list[RelationRequest] | None:
    if items is None:
        return None
    return [
        RelationRequest(
            item.relation_type,
            str(item.target_document_id) if item.target_document_id else None,
            item.target_document_number,
            item.effective_from,
            tuple(item.affected_paths),
            item.note,
        )
        for item in items
    ]


def json_form(raw: str | None, adapter: TypeAdapter, name: str):
    """Multipart cannot nest: tax_types and relations arrive as JSON text."""
    if raw is None or not raw.strip():
        return None
    try:
        return adapter.validate_json(raw)
    except ValidationError as exc:
        raise InvalidInput(f"{name} must be a JSON array: {exc.errors()[0]['msg']}", code="invalid_input") from exc


def present(**fields) -> dict:
    return {name: value for name, value in fields.items() if value is not None}


# ------------------------------------------------------------------ reads


@router.get("", response_model=LegalDocumentPage, dependencies=READ)
async def list_documents(
    q: str | None = Query(None, max_length=200, description="Document number or title, case-insensitive"),
    tax_type: str | None = Query(None, max_length=20),
    status: DocumentStatusFilter | None = Query(None, description="Computed status (effective_status) on today"),
    document_type: str | None = Query(None, max_length=50),
    as_of_date: date | None = Query(None, description="Only documents in force on that day"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.list_documents(q=q, tax_type=tax_type, status=status, document_type=document_type,
                                        as_of=as_of_date, page=page, size=size)


@router.get("/{document_id}", response_model=LegalDocumentDetail, dependencies=READ)
async def document_detail(document_id: UUID, service: LegalAdminService = Depends(get_legal_admin_service)) -> dict:
    return await service.document(str(document_id))


@router.get("/{document_id}/versions/{version_id}/preview", response_model=LegalVersionPreview, dependencies=READ)
async def preview_version(
    document_id: UUID,
    version_id: UUID,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.preview(str(document_id), str(version_id), page=page, size=size)


@router.get("/{document_id}/chunks", response_model=LegalChunkPage, dependencies=READ)
async def document_chunks(
    document_id: UUID,
    structure_path: str | None = Query(None, max_length=512, description='e.g. "Điều 3" (includes its clauses)'),
    status: ChunkStatus | None = None,
    version_id: UUID | None = None,
    chunk_id: UUID | None = Query(None, description="Open one cited chunk"),
    reading: bool = Query(False, description="Reading view: leave out clauses already inside their article chunk"),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.chunks(
        str(document_id), structure_path=structure_path, status=status,
        version_id=str(version_id) if version_id else None, chunk_id=str(chunk_id) if chunk_id else None,
        reading=reading, page=page, size=size,
    )


# The file a version was ingested from, served as stored (the Java proxy keeps only content-type: the page names it)
FILE_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "html": "text/html; charset=utf-8",
    "htm": "text/html; charset=utf-8",
}


@router.get("/{document_id}/reading", response_model=LegalReading, dependencies=READ)
async def document_reading(
    document_id: UUID,
    version_id: UUID | None = Query(None, description="Default: the version in use"),
    chunk_id: UUID | None = Query(None, description="A cited chunk to mark in the text"),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    """The whole text of a version for the reading page: articles with their Chương/Mục, the preamble, the list of
    appendices (each read with GET /chunks?chunk_id=), and the cited chunk's place."""
    return await service.reading(str(document_id), version_id=str(version_id) if version_id else None,
                                 chunk_id=str(chunk_id) if chunk_id else None)


@router.get("/{document_id}/versions/{version_id}/file", dependencies=READ,
            responses={200: {"content": {media: {} for media in sorted(set(FILE_TYPES.values()))}}})
async def version_file(
    document_id: UUID, version_id: UUID, service: LegalAdminService = Depends(get_legal_admin_service)
) -> Response:
    content, ext = await service.original_file(str(document_id), str(version_id))
    return Response(content, media_type=FILE_TYPES.get(ext, "application/octet-stream"),
                    headers={"Cache-Control": "private, max-age=300"})


@router.get("/{document_id}/status", dependencies=READ)
async def document_status(document_id: UUID, service: DocumentService = Depends(get_document_service)) -> dict:
    return await service.status(str(document_id))


@router.get("/{document_id}/validity", dependencies=READ)
async def document_validity(document_id: UUID, service: DocumentService = Depends(get_document_service)) -> dict:
    return await service.validity(str(document_id))


@audit_router.get("/audit", response_model=AuditPage, dependencies=READ)
async def audit_log(
    document_id: UUID | None = None,
    actor_id: int | None = Query(None, gt=0),
    action: AuditAction | None = None,
    date_from: date | None = None,
    date_to: date | None = Query(None, description="Inclusive (UTC day)"),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.audit(document_id=str(document_id) if document_id else None, actor_id=actor_id,
                               action=action, date_from=date_from, date_to=date_to, page=page, size=size)


# ------------------------------------------------------------------ writes


@router.post("", response_model=DocumentJobCreated, dependencies=WRITE)
async def ingest_document(
    request: DocumentIngestRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> DocumentJobCreated:
    """Spring Boot already stored the file in MinIO. The document becomes a draft and needs a publish."""
    metadata = request.model_dump(exclude={"document_id", "replaces", "uploaded_by", "minio_key"})
    result = await service.register_stored(
        actor(principal), str(request.document_id) if request.document_id else None, request.minio_key, metadata,
        [str(target) for target in request.replaces],
    )
    return DocumentJobCreated(**result)


@router.post("/upload", response_model=DocumentJobCreated, dependencies=WRITE)
async def upload_document(
    file: UploadFile = File(...),
    document_number: str = Form(..., min_length=1, max_length=100),
    title: str = Form(..., min_length=1),
    document_type: str = Form("thong_tu", max_length=50),
    issuer: str | None = Form(None, max_length=255),
    issued_date: date | None = Form(None),
    effective_from: date | None = Form(None),
    effective_to: date | None = Form(None),
    source_type: str = Form("legal"),
    tax_types: str | None = Form(None, description='JSON array of tax codes, e.g. ["VAT"]'),
    relations: str | None = Form(None, description="JSON array of RelationIn"),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> DocumentJobCreated:
    """Store the file in MinIO, create the draft (version `ingesting`) and queue its stage-mode ingestion."""
    content = await file.read(settings.legal_upload_max_bytes + 1)
    metadata = {
        "document_number": document_number, "title": title, "document_type": document_type, "issuer": issuer,
        "issued_date": issued_date, "effective_from": effective_from, "effective_to": effective_to,
        "source_type": "user_guide" if source_type == "user_guide" else "legal",
    }
    result = await service.upload(
        actor(principal), file.filename, content, metadata,
        relation_requests(json_form(relations, RELATIONS, "relations")) or [],
        json_form(tax_types, TAX_TYPES, "tax_types"),
    )
    return DocumentJobCreated(**result)


INSPECT_SECONDS = 20


@router.post("/inspect", response_model=DocumentInspection, dependencies=WRITE)
async def inspect_upload(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> DocumentInspection:
    """Suggest the upload form's fields from the file itself (number, type, title, issuer, dates). Nothing is stored
    and no model is called; the reviewer checks every field before uploading."""
    content = await file.read(settings.legal_upload_max_bytes + 1)
    if len(content) > settings.legal_upload_max_bytes:
        return DocumentInspection(fields={}, source="none", readable=False, reason="too_large")
    try:
        ocr_pages = settings.legal_ocr_max_pages if settings.model_vision else 0
        result = await asyncio.wait_for(asyncio.to_thread(inspect_document, file.filename, content, ocr_pages),
                                        timeout=INSPECT_SECONDS)
    except TimeoutError:
        return DocumentInspection(fields={}, source="none", readable=True, reason="timeout")
    return DocumentInspection(**result)


@router.post("/{document_id}/versions", response_model=DocumentJobCreated, dependencies=WRITE)
async def upload_version(
    document_id: UUID,
    file: UploadFile = File(...),
    document_number: str | None = Form(None, min_length=1, max_length=100),
    title: str | None = Form(None, min_length=1),
    document_type: str | None = Form(None, max_length=50),
    issuer: str | None = Form(None, max_length=255),
    issued_date: date | None = Form(None),
    effective_from: date | None = Form(None),
    effective_to: date | None = Form(None),
    tax_types: str | None = Form(None, description='JSON array of tax codes, e.g. ["VAT"]'),
    relations: str | None = Form(None, description="JSON array of RelationIn, applied on publish"),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> DocumentJobCreated:
    """Replacement file for a document; chat keeps the active version until this one is published."""
    content = await file.read(settings.legal_upload_max_bytes + 1)
    changes = present(document_number=document_number, title=title, document_type=document_type, issuer=issuer,
                      issued_date=issued_date, effective_from=effective_from, effective_to=effective_to)
    result = await service.upload_version(
        actor(principal), str(document_id), file.filename, content, changes,
        relation_requests(json_form(relations, RELATIONS, "relations")), json_form(tax_types, TAX_TYPES, "tax_types"),
    )
    return DocumentJobCreated(**result)


@router.patch("/{document_id}", response_model=MetadataUpdated, dependencies=WRITE)
async def update_document(
    document_id: UUID,
    body: DocumentMetadataPatch,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    return await service.update_metadata(actor(principal), str(document_id), changes, body.reason)


@router.delete("/{document_id}", status_code=204, dependencies=WRITE)
async def delete_draft(
    document_id: UUID,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> Response:
    """Only a document that was never published; otherwise 409 document_published (withdraw it instead)."""
    await service.delete_draft(actor(principal), str(document_id))
    return Response(status_code=204)


@router.put("/{document_id}/relations", response_model=RelationsUpdated, dependencies=WRITE)
async def replace_relations(
    document_id: UUID,
    body: RelationsUpdate,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.replace_relations(actor(principal), str(document_id), relation_requests(body.relations),
                                           body.reason)


@router.post("/{document_id}/versions/{version_id}/publish", response_model=VersionActionResult,
             dependencies=WRITE)
async def publish_version(
    document_id: UUID,
    version_id: UUID,
    body: PublishRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    expected = str(body.expected_active_version_id) if body.expected_active_version_id else None
    return await service.publish(actor(principal), str(document_id), str(version_id), expected)


@router.post("/{document_id}/versions/{version_id}/reject", response_model=VersionActionResult, dependencies=WRITE)
async def reject_version(
    document_id: UUID,
    version_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.reject(actor(principal), str(document_id), str(version_id), body.reason)


@router.post("/{document_id}/versions/{version_id}/restore", response_model=VersionActionResult,
             dependencies=WRITE)
async def restore_version(
    document_id: UUID,
    version_id: UUID,
    body: RestoreRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    expected = str(body.expected_active_version_id) if body.expected_active_version_id else None
    return await service.restore(actor(principal), str(document_id), str(version_id), expected, body.reason)


@router.post("/{document_id}/withdraw", response_model=VersionActionResult, dependencies=WRITE)
async def withdraw_document(
    document_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.withdraw(actor(principal), str(document_id), body.reason)


@router.post("/{document_id}/reinstate", response_model=VersionActionResult, dependencies=WRITE)
async def reinstate_document(
    document_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.reinstate(actor(principal), str(document_id), body.reason)
