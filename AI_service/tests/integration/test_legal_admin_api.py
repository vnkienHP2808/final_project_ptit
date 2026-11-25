"""Acceptance over HTTP and the worker (spec 1 criteria, spec 8 integration 1-6): real PostgreSQL; models,
MinIO and Redis are fakes."""

import asyncio
import json
from collections import Counter
from types import SimpleNamespace

import httpx
import pytest
from fakeredis import aioredis as fakeredis_aio

import app.bootstrap as bootstrap
import app.workers.consumer as consumer
from app.auth import create_internal_token
from app.config import get_settings
from app.infrastructure.messaging.redis import redis_dependency
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.document_registry import SqlAlchemyDocumentRegistry
from app.main import app
from app.modules.ingestion.domain.lifecycle import AUDIT_ACTIONS
from app.modules.ingestion.service import DocumentService
from tests.conftest import FakeEmbeddingService, FakeObjectStorage, RecordingCorpusEvents
from tests.integration.legal_admin_helpers import (
    BEFORE_SWITCH,
    CHANGED_CLAUSE,
    CLAUSE,
    START,
    SWITCH,
    docx_bytes,
    make_pipeline,
    make_service,
    search,
)

pytestmark = pytest.mark.integration
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
async def legal(session_factory, monkeypatch):
    redis = fakeredis_aio.FakeRedis(decode_responses=True)
    storage, events, embedder = FakeObjectStorage(), RecordingCorpusEvents(), FakeEmbeddingService()
    service = make_service(session_factory, storage, events, redis)
    pipeline = make_pipeline(session_factory, storage, embedder)

    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[redis_dependency] = lambda: redis
    app.dependency_overrides[bootstrap.get_legal_admin_service] = lambda: service

    async def document_service():  # never a real MinioObjectStorage
        async with session_factory() as session:
            yield DocumentService(SqlAlchemyDocumentRegistry(session, redis), storage)
            await session.commit()

    app.dependency_overrides[bootstrap.get_document_service] = document_service
    monkeypatch.setattr(bootstrap, "get_ingestion_pipeline", lambda: pipeline)
    monkeypatch.setattr(consumer, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(consumer, "schedule_callback", lambda job: None)
    token = create_internal_token(get_settings(), user_id="7", roles=["TAX_REVIEWER"])
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"}) as http:
        yield SimpleNamespace(http=http, storage=storage, events=events, embedder=embedder)
    app.dependency_overrides.clear()


async def upload(http, content: bytes, number: str, effective_from=START, relations=None) -> dict:
    data = {"document_number": number, "title": f"Thông tư {number}", "effective_from": effective_from.isoformat()}
    if relations is not None:
        data["relations"] = json.dumps(relations)
    response = await http.post("/ai/documents/upload", data=data, files={"file": ("law.docx", content, DOCX)})
    assert response.status_code == 200, response.text
    return response.json()


async def upload_version(http, document_id: str, content: bytes) -> httpx.Response:
    return await http.post(f"/ai/documents/{document_id}/versions", files={"file": ("law-v.docx", content, DOCX)})


async def run_job(job_id: str) -> None:
    assert await consumer.process_job(job_id) is True


async def publish(http, created: dict, expected: str | None = None) -> httpx.Response:
    return await http.post(f"/ai/documents/{created['document_id']}/versions/{created['version_id']}/publish",
                           json={"expected_active_version_id": expected})


async def test_reviewer_lifecycle_over_http(legal, session_factory, tmp_path):
    http = legal.http
    v1 = await upload(http, docx_bytes(tmp_path, "99/2099/TT-TEST"), "99/2099/TT-TEST")
    document_id = v1["document_id"]
    await run_job(v1["job_id"])
    detail = (await http.get(f"/ai/documents/{document_id}")).json()
    assert detail["status"] == "in_review" and detail["pending_version"]["review_status"] == "in_review"
    assert await search(session_factory) == []  # criterion 1: not in chat before publish
    assert (await publish(http, v1)).status_code == 200
    before = await search(session_factory)
    assert before and {c.document_id for c in before} == {document_id}
    [cited] = [c.chunk_id for c in before if "hàng hóa, dịch vụ xuất khẩu" in c.content]

    changed = docx_bytes(tmp_path, "99/2099/TT-TEST", {CLAUSE: CHANGED_CLAUSE})
    response = await upload_version(http, document_id, changed)
    assert response.status_code == 200, response.text
    v2 = response.json()
    await run_job(v2["job_id"])
    during = await search(session_factory)  # criterion 2: the draft changes nothing the chat sees
    assert during and {c.chunk_id for c in during} == {c.chunk_id for c in before}
    assert not any("hàng hóa xuất khẩu và" in c.content for c in during)
    preview = (await http.get(f"/ai/documents/{document_id}/versions/{v2['version_id']}/preview")).json()
    assert preview["against_version_id"] == v1["version_id"] and preview["diff"]["changed"]
    stale = await publish(http, v2)
    assert stale.status_code == 409 and stale.json()["code"] == "stale_active_version"
    assert (await publish(http, v2, v1["version_id"])).status_code == 200
    after = await search(session_factory)
    assert any("hàng hóa xuất khẩu và" in c.content for c in after) and cited not in {c.chunk_id for c in after}

    page = (await http.get(f"/ai/documents/{document_id}/chunks", params={"chunk_id": cited})).json()
    [chunk] = page["items"]  # criterion 4: an old citation still opens, with its replacement
    assert chunk["status"] == "superseded" and chunk["replaced_by"]["version_id"] == v2["version_id"]

    calls = len(legal.embedder.calls)
    restored = await http.post(f"/ai/documents/{document_id}/versions/{v1['version_id']}/restore",
                               json={"expected_active_version_id": v2["version_id"], "reason": "Bản mới sai số liệu"})
    assert restored.status_code == 200, restored.text
    assert len(legal.embedder.calls) == calls and cited in {c.chunk_id for c in await search(session_factory)}


async def test_replacement_over_http_keeps_the_past_answerable(legal, session_factory, tmp_path):
    http = legal.http
    a = await upload(http, docx_bytes(tmp_path, "11/2026/TT-TEST"), "11/2026/TT-TEST")
    await run_job(a["job_id"])
    assert (await publish(http, a)).status_code == 200
    relation = {"relation_type": "replaces", "target_document_number": "11/2026/TT-TEST",
                "effective_from": SWITCH.isoformat()}
    b = await upload(http, docx_bytes(tmp_path, "22/2026/TT-TEST"), "22/2026/TT-TEST", SWITCH, [relation])
    await run_job(b["job_id"])
    assert (await publish(http, b)).status_code == 200
    old = (await http.get(f"/ai/documents/{a['document_id']}")).json()
    assert old["status"] == "active" and old["effective_status"] == "superseded"  # criterion 3, plan deviation 4
    assert old["effective_to"] == SWITCH.isoformat()
    validity = (await http.get(f"/ai/documents/{a['document_id']}/validity")).json()
    assert validity["status"] == "superseded" and validity["superseded_by"] == [b["document_id"]]
    assert [r["document_id"] for r in old["relations"]["incoming"]] == [b["document_id"]]
    past = await search(session_factory, BEFORE_SWITCH)
    assert past and {c.document_id for c in past} == {a["document_id"]}
    now = await search(session_factory)
    assert now and {c.document_id for c in now} == {b["document_id"]}
    assert legal.events.payloads[-1]["related_document_ids"] == [a["document_id"]]
    listed = (await http.get("/ai/documents", params={"status": "superseded"})).json()["items"]
    assert [d["document_id"] for d in listed] == [a["document_id"]]


async def test_concurrent_publishes_and_second_drafts_over_http(legal, tmp_path):
    http = legal.http
    created = await upload(http, docx_bytes(tmp_path, "1/2026/TT"), "1/2026/TT")
    await run_job(created["job_id"])
    responses = await asyncio.gather(publish(http, created), publish(http, created))
    assert sorted(r.status_code for r in responses) == [200, 409]
    changed = docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE})
    first = await upload_version(http, created["document_id"], changed)
    assert first.status_code == 200
    second = await upload_version(http, created["document_id"], docx_bytes(tmp_path, "1/2026/TT-v3"))
    assert second.status_code == 409 and second.json()["code"] == "pending_version_exists"


async def test_every_write_leaves_an_audit_entry_with_before_and_after(legal, tmp_path):
    http = legal.http
    v1 = await upload(http, docx_bytes(tmp_path, "1/2026/TT"), "1/2026/TT")
    document_id = v1["document_id"]
    await run_job(v1["job_id"])
    assert (await publish(http, v1)).status_code == 200
    reason = {"reason": "Rà soát định kỳ"}
    patched = await http.patch(f"/ai/documents/{document_id}", json={"title": "Tiêu đề mới", **reason})
    assert patched.status_code == 200
    relations = await http.put(f"/ai/documents/{document_id}/relations", json={"relations": [], **reason})
    assert relations.status_code == 200
    assert (await http.post(f"/ai/documents/{document_id}/withdraw", json=reason)).status_code == 200
    assert (await http.post(f"/ai/documents/{document_id}/reinstate", json=reason)).status_code == 200
    changed = docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE})
    v2 = (await upload_version(http, document_id, changed)).json()
    await run_job(v2["job_id"])
    reject_v2 = await http.post(f"/ai/documents/{document_id}/versions/{v2['version_id']}/reject", json=reason)
    assert reject_v2.status_code == 200
    v3 = (await upload_version(http, document_id, changed)).json()  # a rejected file may be uploaded again
    await run_job(v3["job_id"])
    assert (await publish(http, v3, v1["version_id"])).status_code == 200
    restored = await http.post(f"/ai/documents/{document_id}/versions/{v1['version_id']}/restore",
                               json={"expected_active_version_id": v3["version_id"], **reason})
    assert restored.status_code == 200
    other = await upload(http, docx_bytes(tmp_path, "2/2026/TT"), "2/2026/TT")
    await run_job(other["job_id"])
    reject_path = f"/ai/documents/{other['document_id']}/versions/{other['version_id']}/reject"
    rejected = await http.post(reject_path, json=reason)
    assert rejected.status_code == 200
    assert (await http.delete(f"/ai/documents/{other['document_id']}")).status_code == 204

    entries = (await http.get("/ai/admin/audit", params={"size": 100})).json()["items"]
    assert set(Counter(e["action"] for e in entries)) == set(AUDIT_ACTIONS)  # spec 8 integration 6
    for entry in entries:
        assert entry["actor_id"] == 7 and entry["actor_roles"] == ["TAX_REVIEWER"]
        assert (entry["before"] is None) == (entry["action"] == "upload"), entry
        assert (entry["after"] is None) == (entry["action"] == "delete_draft"), entry
    mine = (await http.get("/ai/admin/audit", params={"document_id": other["document_id"]})).json()["items"]
    assert [e["action"] for e in mine] == ["delete_draft", "reject", "upload"]


async def test_authentication_and_roles_over_http(legal):
    anonymous = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    accountant = create_internal_token(get_settings(), user_id="9", roles=["ACCOUNTANT"])
    headers = {"Authorization": f"Bearer {accountant}"}
    async with anonymous as client:
        missing = await client.get("/ai/documents")
        assert missing.status_code == 401 and missing.json()["code"] == "missing_token"
        write = await client.post("/ai/documents/upload", headers=headers,
                                  data={"document_number": "1/2026/TT", "title": "x"},
                                  files={"file": ("law.docx", b"x", DOCX)})
        assert write.status_code == 403 and write.json()["code"] == "role_forbidden"
        assert (await client.get("/ai/documents", headers=headers)).status_code == 200
