"""End-to-end through the HTTP API: register document -> worker ingests -> chat with citations -> history,
expert review, usage. Real PostgreSQL/pgvector; fake LLM, embeddings, Redis and MinIO."""

from datetime import date
from functools import partial

import httpx
import pytest
from fakeredis import aioredis as fakeredis_aio
from sqlalchemy import select

import app.dependencies as dependencies
import app.workers.consumer as consumer
from app.auth import create_internal_token
from app.bootstrap import get_idempotency_store
from app.config import Settings, get_settings
from app.db import get_session
from app.graphs.tax_qa.nodes import TaxQADeps
from app.graphs.tax_qa.schemas import AnswerResult, IntentResult, RewriteResult
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork
from app.main import app
from app.models.ai_tables import AIJob, AITrace, ChatSession, LegalChunk
from app.modules.ingestion.admin_service import LegalAdminService
from app.redis_client import redis_dependency
from app.services.chat import ChatService
from app.services.ingestion.pipeline import IngestionPipeline, TagResult
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService, FakeLLMGateway, FakeObjectStorage, add_idempotency_key
from tests.integration.test_ingestion_retrieval import downloader_for

pytestmark = pytest.mark.integration


@pytest.fixture
def gateway() -> FakeLLMGateway:
    return FakeLLMGateway(
        {
            "tag_document": TagResult(tax_types=["VAT"]),
            "intent": IntentResult(intent="tax_question", tax_type="VAT", confidence=0.9),
            "rewrite": RewriteResult(query="thuế suất 0% hàng hóa xuất khẩu", keywords=["xuất khẩu", "thuế suất"]),
            "answer": lambda user: AnswerResult(
                answer="Hàng hóa xuất khẩu áp dụng thuế suất 0% [C1].",
                citations=[{"label": "C1", "quote": "Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu."}],
                confidence=0.85,
            ),
        }
    )


@pytest.fixture
async def client(session_factory, gateway, tmp_path, monkeypatch):
    settings = Settings(_env_file=None, relevance_threshold=0.35)
    redis = fakeredis_aio.FakeRedis(decode_responses=True)
    embedder = FakeEmbeddingService()
    retrieval = RetrievalService(session_factory, embedder, reranker=None, settings=settings)
    pipeline = IngestionPipeline(session_factory, embedder, gateway, downloader_for(tmp_path), redis, settings)

    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[dependencies.get_chat_service] = lambda: ChatService(
        session_factory, TaxQADeps(gateway=gateway, retrieval=retrieval, settings=settings)
    )
    app.dependency_overrides[redis_dependency] = lambda: redis
    app.dependency_overrides[dependencies.get_legal_admin_service] = lambda: LegalAdminService(
        partial(SqlAlchemyLegalAdminUnitOfWork, session_factory, redis), FakeObjectStorage(), None, 5_000_000
    )
    app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)
    monkeypatch.setattr(dependencies, "get_ingestion_pipeline", lambda: pipeline)
    monkeypatch.setattr(consumer, "get_session_factory", lambda: session_factory)
    # .env gốc bật TAX_ALERT_SCAN_ENABLED: job quét thuế chạy thật qua DB dev (không có job của test), vướng khóa ngoại
    # tax_alerts_job_id_fkey. Worker dùng bản sao cấu hình có cờ tắt; các giá trị khác (tên stream, nhóm) giữ nguyên
    worker_settings = get_settings().model_copy(update={"tax_alert_scan_enabled": False})
    monkeypatch.setattr(consumer, "get_settings", lambda: worker_settings)
    monkeypatch.setattr(consumer, "schedule_callback", lambda job: None)

    token = create_internal_token(get_settings(), user_id="7", roles=["OWNER"])
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
        event_hooks={"request": [add_idempotency_key]},
    ) as http:
        http.redis = redis  # type: ignore[attr-defined]
        yield http
    app.dependency_overrides.clear()


async def test_routes_require_internal_jwt(client) -> None:
    response = await client.get("/ai/jobs/00000000-0000-0000-0000-000000000000", headers={"Authorization": ""})
    assert response.status_code == 401
    assert (await client.get("/health", headers={"Authorization": ""})).status_code == 200


async def test_document_ingestion_then_chat_with_real_citations(client, session_factory, gateway) -> None:
    # 1. Spring Boot registers a document already stored in MinIO.
    created = await client.post(
        "/ai/documents",
        json={
            "minio_key": "legal/99-2099-tt-test.docx",
            "document_number": "99/2099/TT-TEST",
            "title": "Thông tư mẫu hướng dẫn thuế giá trị gia tăng",
            "effective_from": "2026-01-01",
        },
    )
    assert created.status_code == 200, created.text
    document_id, job_id = created.json()["document_id"], created.json()["job_id"]
    assert (await client.redis.xlen("ai:jobs")) == 1

    # 2. The worker processes the queued job.
    assert await consumer.process_job(job_id) is True
    job = (await client.get(f"/ai/jobs/{job_id}")).json()
    assert job["status"] == "done", job
    assert job["result_summary"]["articles"] == 5
    # POST /ai/documents now goes through the draft flow: staged until a reviewer publishes it.
    status = (await client.get(f"/ai/documents/{document_id}/status")).json()
    assert status["status"] == "in_review"
    published = await client.post(
        f"/ai/documents/{document_id}/versions/{created.json()['version_id']}/publish",
        json={"expected_active_version_id": None},
    )
    assert published.status_code == 200, published.text
    status = (await client.get(f"/ai/documents/{document_id}/status")).json()
    assert status["status"] == "active" and status["chunk_count"] > 0
    validity = (await client.get(f"/ai/documents/{document_id}/validity")).json()
    assert validity["status"] == "active" and validity["superseded_by"] == []

    # 3. Ask a question; citations must point at real chunks.
    answer = await client.post(
        "/ai/chat",
        json={
            "session_id": "sess-1",
            "question": "Hàng xuất khẩu chịu thuế suất GTGT bao nhiêu?",
            "company_context": {"tax_method": "khấu trừ"},
        },
    )
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["citations"], body
    async with session_factory() as session:
        chunk = await session.get(LegalChunk, body["citations"][0]["chunk_id"])
        assert chunk is not None and chunk.document_id == document_id
        traces = list(await session.scalars(select(AITrace).where(AITrace.trace_id == body["trace_id"])))
        assert {t.node_name for t in traces} >= {"classify_intent", "rewrite_query", "generate_with_citation"}

    # 4. Follow-up question sees the history in the rewrite prompt.
    await client.post("/ai/chat", json={"session_id": "sess-1", "question": "Còn dịch vụ cấp tín dụng thì sao?"})
    rewrite_prompts = [c["user"] for c in gateway.calls if c["task"] == "rewrite"]
    assert "Hàng xuất khẩu chịu thuế suất GTGT bao nhiêu?" in rewrite_prompts[-1]

    history = (await client.get("/ai/chat/sess-1")).json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant", "user", "assistant"]
    assert history["messages"][1]["citations"][0]["chunk_id"] == body["citations"][0]["chunk_id"]

    # 5. Expert review of the first answer.
    reviewed = await client.post(
        "/ai/chat/sess-1/expert-review",
        json={"message_id": body["message_id"], "approved": True},
    )
    # Reviewing this answer must not clear another answer's pending expert review.
    expected_status = (
        "pending_expert"
        if any(m["needs_expert"] and m["message_id"] != body["message_id"] for m in history["messages"])
        else "active"
    )
    assert reviewed.status_code == 200 and reviewed.json()["status"] == expected_status
    history = (await client.get("/ai/chat/sess-1")).json()
    assert history["messages"][1]["reviewed_by"] == 7
    async with session_factory() as session:
        assert (await session.get(ChatSession, "sess-1")).user_id == 7  # JWT sub of the calling user

    # 6. Usage is aggregated from ai_traces.
    usage = (await client.get("/ai/admin/usage", params={"date_to": date.today().isoformat()})).json()
    flows = {row["key"]: row for row in usage["by_flow"]}
    assert flows["tax_qa"]["calls"] >= 6 and flows["ingestion"]["calls"] == 1


async def test_failed_ingestion_is_reported_on_job_and_document(client, session_factory) -> None:
    created = (
        await client.post(
            "/ai/documents",
            json={"minio_key": "legal/scan.pdf", "document_number": "X/2026", "title": "Bản quét"},
        )
    ).json()
    # The fake downloader copies a DOCX under a .pdf name, which pdfplumber cannot read as a PDF.
    await consumer.process_job(created["job_id"])
    job = (await client.get(f"/ai/jobs/{created['job_id']}")).json()
    assert job["status"] == "failed"
    status = (await client.get(f"/ai/documents/{created['document_id']}/status")).json()
    assert status["status"] == "failed"


async def test_unsupported_file_type_is_rejected_upfront(client) -> None:
    response = await client.post(
        "/ai/documents", json={"minio_key": "legal/data.xlsx", "document_number": "X", "title": "Y"}
    )
    assert response.status_code == 422


async def test_unimplemented_flows_queue_jobs_that_fail_explicitly(client, session_factory) -> None:
    job_id = (await client.post("/ai/tax/scan", json={"scope": "full"})).json()["job_id"]
    # The job must be queued on the injected Redis, never on the developer's real Redis.
    assert await client.redis.xlen("ai:jobs") == 1
    await consumer.process_job(job_id)
    async with session_factory() as session:
        job = await session.get(AIJob, job_id)
        assert job.status == "failed" and job.errors[0]["code"] == "HANDLER_NOT_IMPLEMENTED"
