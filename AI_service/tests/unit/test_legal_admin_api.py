"""HTTP contract of the legal corpus admin (spec 5): roles, request mapping, multipart JSON fields, error bodies."""

import time
from datetime import date
from types import SimpleNamespace
from typing import get_args
from unittest.mock import AsyncMock

import httpx
import jwt
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_legal_admin_service
from app.config import get_settings
from app.entrypoints.schemas import AuditAction, ChunkStatus, DocumentStatus, VersionStatus
from app.main import app
from app.modules.ingestion.domain import lifecycle
from app.modules.ingestion.domain.relations import RelationRequest
from app.modules.ingestion.ports import Actor
from app.shared.errors import InvalidInput

DOC = "11111111-1111-1111-1111-111111111111"
VERSION = "22222222-2222-2222-2222-222222222222"
DRAFT = {"document_id": DOC, "version_id": VERSION, "job_id": "33333333-3333-3333-3333-333333333333",
         "status": "queued"}
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def admin():
    fake = SimpleNamespace(
        upload=AsyncMock(return_value=DRAFT),
        upload_version=AsyncMock(return_value=DRAFT),
        register_stored=AsyncMock(return_value=DRAFT),
        update_metadata=AsyncMock(return_value={"document_id": DOC, "updated": ["title"]}),
        publish=AsyncMock(return_value={"document_id": DOC, "version_id": VERSION, "status": "active",
                                        "active_version_id": VERSION, "related_document_ids": []}),
        list_documents=AsyncMock(return_value={"items": [], "page": 1, "size": 20, "total": 0}),
    )
    app.dependency_overrides[get_legal_admin_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_legal_admin_service, None)


def token(*roles: str, sub: str = "7") -> str:
    return create_internal_token(get_settings(), sub, list(roles))


async def call(method: str, path: str, bearer: str | None = None, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {bearer}"} if bearer else {}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.request(method, path, headers=headers, **kwargs)


def test_response_literals_match_the_lifecycle_constants():
    assert get_args(DocumentStatus) == lifecycle.DOCUMENT_STATUSES
    assert get_args(VersionStatus) == lifecycle.VERSION_STATUSES
    assert get_args(ChunkStatus) == lifecycle.CHUNK_STATUSES
    assert get_args(AuditAction) == lifecycle.AUDIT_ACTIONS


async def test_writes_refuse_readers_admins_service_tokens_and_bad_tokens(admin):
    body = {"json": {"title": "Tiêu đề", "reason": "đính chính"}}
    url = f"/ai/documents/{DOC}"
    for roles in (["ACCOUNTANT"], ["ADMIN"], []):
        response = await call("PATCH", url, token(*roles), **body)
        assert response.status_code == 403 and response.json()["code"] == "role_forbidden", roles
    service = await call("PATCH", url, token("OWNER", sub="ai-service"), **body)
    assert service.status_code == 403 and service.json()["code"] == "service_principal_forbidden"
    settings = get_settings()
    now = int(time.time())
    expired = jwt.encode({"iss": settings.internal_jwt_issuer, "sub": "7", "roles": ["OWNER"], "iat": now - 120,
                          "exp": now - 60}, settings.internal_jwt_secret, algorithm="HS256")
    assert (await call("PATCH", url, expired, **body)).json()["code"] == "token_expired"
    forged = jwt.encode({"iss": settings.internal_jwt_issuer, "sub": "7", "roles": ["OWNER"], "iat": now,
                         "exp": now + 60}, "another-secret-0123456789abcdef0123", algorithm="HS256")
    assert (await call("PATCH", url, forged, **body)).json()["code"] == "invalid_token"
    assert (await call("PATCH", url, None, **body)).status_code == 401
    admin.update_metadata.assert_not_awaited()


async def test_reviewer_and_owner_reach_the_use_case_as_themselves(admin):
    for roles, user in ((["TAX_REVIEWER"], "7"), (["OWNER"], "8")):
        response = await call("PATCH", f"/ai/documents/{DOC}", token(*roles, sub=user),
                              json={"title": "Tiêu đề", "issuer": None, "reason": "đính chính"})
        assert response.status_code == 200, response.text
        actor, document_id, changes, reason = admin.update_metadata.await_args.args
        assert actor == Actor(int(user), tuple(roles)) and document_id == DOC
        assert changes == {"title": "Tiêu đề", "issuer": None} and reason == "đính chính"


async def test_patch_cannot_clear_required_fields(admin):
    response = await call("PATCH", f"/ai/documents/{DOC}", token("OWNER"), json={"title": None, "reason": "x"})
    assert response.status_code == 422 and response.json()["code"] == "invalid_input"


async def test_upload_parses_json_relations_and_tax_types(admin):
    relations = ('[{"relation_type": "replaces", "target_document_number": "68/2026/NĐ-CP",'
                 ' "effective_from": "2026-07-01"}]')
    response = await call(
        "POST", "/ai/documents/upload", token("TAX_REVIEWER"),
        data={"document_number": "1/2026/TT", "title": "Thông tư", "effective_from": "2026-07-01",
              "tax_types": '["VAT"]', "relations": relations},
        files={"file": ("law.docx", b"content", DOCX)},
    )
    assert response.status_code == 200, response.text
    assert response.json() == DRAFT
    actor, filename, content, metadata, requests, tax_types = admin.upload.await_args.args
    assert (actor.user_id, filename, content, tax_types) == (7, "law.docx", b"content", ["VAT"])
    assert metadata["effective_from"] == date(2026, 7, 1) and metadata["source_type"] == "legal"
    assert requests == [RelationRequest("replaces", None, "68/2026/NĐ-CP", date(2026, 7, 1), (), None)]


async def test_malformed_json_form_fields_are_422_before_the_use_case(admin):
    response = await call("POST", "/ai/documents/upload", token("OWNER"),
                          data={"document_number": "1", "title": "T", "relations": "{not json"},
                          files={"file": ("law.docx", b"x", DOCX)})
    assert response.status_code == 422 and response.json()["code"] == "invalid_input"
    admin.upload.assert_not_awaited()


async def test_publish_requires_the_expected_active_version_key(admin):
    url = f"/ai/documents/{DOC}/versions/{VERSION}/publish"
    assert (await call("POST", url, token("OWNER"), json={})).status_code == 422
    ok = await call("POST", url, token("OWNER"), json={"expected_active_version_id": None})
    assert ok.status_code == 200 and admin.publish.await_args.args[1:] == (DOC, VERSION, None)


async def test_reads_are_open_to_every_authenticated_role(admin):
    response = await call("GET", "/ai/documents", token("ACCOUNTANT"), params={"q": "thuế", "size": 5})
    assert response.status_code == 200 and admin.list_documents.await_args.kwargs["size"] == 5
    assert (await call("GET", "/ai/documents", token("ACCOUNTANT"), params={"size": 101})).status_code == 422


async def test_the_list_filter_accepts_every_computed_status(admin):
    for status in (*lifecycle.DOCUMENT_STATUSES, "not_yet_effective"):
        response = await call("GET", "/ai/documents", token("ACCOUNTANT"), params={"status": status})
        assert response.status_code == 200, (status, response.text)
        assert admin.list_documents.await_args.kwargs["status"] == status
    assert (await call("GET", "/ai/documents", token("ACCOUNTANT"), params={"status": "x"})).status_code == 422


async def test_replaces_must_be_document_ids(admin):
    body = {"minio_key": "legal/a.docx", "document_number": "1/2026/TT", "title": "T", "replaces": ["not-a-uuid"]}
    response = await call("POST", "/ai/documents", token("OWNER"), json=body)
    assert response.status_code == 422 and response.json()["code"] == "invalid_input"
    admin.register_stored.assert_not_awaited()
    ok = await call("POST", "/ai/documents", token("OWNER"), json={**body, "replaces": [DOC]})
    assert ok.status_code == 200 and admin.register_stored.await_args.args[4] == [DOC]


async def test_ambiguous_target_errors_list_the_candidates(admin):
    admin.upload.side_effect = InvalidInput("ambiguous", code="ambiguous_relation_target",
                                            extra={"candidates": [{"document_id": "a"}]})
    response = await call("POST", "/ai/documents/upload", token("OWNER"), data={"document_number": "1", "title": "T"},
                          files={"file": ("law.docx", b"x", DOCX)})
    assert response.status_code == 422
    assert response.json() == {"code": "ambiguous_relation_target", "detail": "ambiguous",
                               "candidates": [{"document_id": "a"}]}
