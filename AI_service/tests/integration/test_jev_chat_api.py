"""JEV chat through HTTP and PostgreSQL, using only synthetic sources and fake providers.

These verify the chatbot's wiring and persisted conversation, not model quality.
"""

import asyncio
import time
from datetime import date
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from app.auth import create_internal_token
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import Settings, get_settings
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.infrastructure.persistence.models import AITrace, LegalChunk, LegalDocument
from app.main import app
from app.modules.tax_qa.application.jev_guard import JevGuard
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.workflows.graph import TaxQADeps
from app.modules.tax_qa.workflows.schemas import AnswerResult, RewriteResult
from app.services.chat import ChatService
from app.services.retrieval import RetrievalService
from app.shared.errors import JevUnavailableError
from tests.conftest import FakeEmbeddingService, add_idempotency_key
from tests.unit.test_jev_guard import FakeDecisions
from tests.unit.test_tax_qa_graph import base_gateway

pytestmark = pytest.mark.integration

QUOTE = "Tài sản dùng trong văn phòng áp dụng giới hạn tổng hợp 600 đơn vị."
SOURCE = f"{QUOTE} Tài sản dùng để vận chuyển không áp dụng giới hạn tổng hợp này."
QUERY = "quy tắc tài sản tổng hợp"


class ConversationDecisions(FakeDecisions):
    """Canned decisions, deliberately independent of any real tax-law benchmark."""

    slow_at = None
    fail_at = None

    async def ask(self, state, questions, trace, node_name):
        if self.slow_at == node_name:
            await asyncio.Event().wait()
        if self.fail_at == node_name:
            raise JevUnavailableError("synthetic provider failure")
        if node_name == "jev_route_and_guard":
            facts = [state["question"], *(m["content"] for m in state["history"] if m["role"] == "user")]
            self.missing = not any("văn phòng" in fact for fact in facts)
        if trace:
            trace.record(node_name, time.perf_counter(), model_name="fake/jev", estimated_cost=0.0)
        return await super().ask(state, questions, trace, node_name)


@pytest.fixture
async def jev_chat(session_factory):
    settings = Settings(_env_file=None, enable_jev=True, relevance_threshold=0.35)
    embedder = FakeEmbeddingService()
    async with session_factory() as session:
        document = LegalDocument(
            document_number="SYNTHETIC-JEV-API",
            title="Nguồn tổng hợp kiểm thử; không phải luật",
            minio_key="test/synthetic.txt",
            document_type="test",
            status="active",
            effective_from=date(2020, 1, 1),
        )
        session.add(document)
        await session.flush()
        chunk = LegalChunk(
            document_id=document.id,
            structure_path="Điều 1",
            content=SOURCE,
            token_count=80,
            tax_types=["VAT"],
            embedding=await embedder.embed_query(QUERY),
            embedding_model=embedder.model_name,
        )
        session.add(chunk)
        await session.commit()
        chunk_id = chunk.id

    gateway = base_gateway(
        rewrite=RewriteResult(query=QUERY, keywords=["tài sản"]),
        answer=AnswerResult(
            answer="Với mục đích dùng trong văn phòng, giới hạn tổng hợp là 600 đơn vị [C1].",
            citations=[{"label": "C1", "quote": QUOTE}],
            confidence=0.9,
        ),
    )
    provider = ConversationDecisions()
    retrieval = RetrievalService(session_factory, embedder, reranker=None, settings=settings)
    deps = TaxQADeps(gateway=gateway, retrieval=retrieval, settings=settings, jev=JevGuard(provider, settings))
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_chat_service] = lambda: ChatService(session_factory, deps)
    app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)
    token = create_internal_token(get_settings(), user_id="7", roles=["OWNER"])
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {token}"},
            event_hooks={"request": [add_idempotency_key]},
        ) as client:
            yield SimpleNamespace(
                client=client, provider=provider, gateway=gateway, settings=settings, chunk_id=chunk_id
            )
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


async def ask(chat, question="Tài sản dùng trong văn phòng áp dụng giới hạn nào?", session_id="jev-api"):
    response = await chat.client.post("/ai/chat", json={"session_id": session_id, "question": question})
    assert response.status_code == 200, response.text
    return response.json()


async def test_clarification_then_answer_keeps_history_sources_and_trace(jev_chat, session_factory):
    first = await ask(jev_chat, "Tài sản áp dụng giới hạn nào?")
    assert first["status"] == "needs_clarification" and first["clarification"] == clarification_for("purpose")
    assert first["citations"] == []
    assert not any(c["task"] == "answer" for c in jev_chat.gateway.calls)

    second = await ask(jev_chat, "Chỉ dùng trong văn phòng.")
    assert second["status"] == "answered" and second["clarification"] is None
    assert second["citations"][0]["chunk_id"] == jev_chat.chunk_id
    assert second["citation_check"]["jev_checked"] is True
    routes = [state for state, _, node in jev_chat.provider.calls if node == "jev_route_and_guard"]
    assert any(m["content"] == "Tài sản áp dụng giới hạn nào?" for m in routes[-1]["history"])
    history = (await jev_chat.client.get("/ai/chat/jev-api")).json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant", "user", "assistant"]
    assert history["messages"][-1]["citations"][0]["chunk_id"] == jev_chat.chunk_id
    async with session_factory() as session:
        traces = list(await session.scalars(select(AITrace).where(AITrace.trace_id == second["trace_id"])))
    assert {t.node_name for t in traces} >= {
        "jev_route_and_guard",
        "jev_rerank_chunks",
        "jev_verify_citations",
        "generate_with_citation",
    }


@pytest.mark.parametrize("node", ["jev_route_and_guard", "jev_verify_citations"])
async def test_provider_failure_keeps_error_code_and_withholds_draft(jev_chat, node):
    jev_chat.provider.fail_at = node
    result = await ask(jev_chat)
    assert result["status"] == "error"
    assert result["error_code"] == "jev_unavailable"
    assert result["citations"] == [] and "600" not in result["answer"]
    history = (await jev_chat.client.get("/ai/chat/jev-api")).json()
    assert len(history["messages"]) == 2
    assert history["messages"][-1]["content"] == result["answer"]
    assert not any(c["task"] == "intent" for c in jev_chat.gateway.calls)


async def test_a_failed_jev_ranking_falls_back_to_the_local_ranking(jev_chat, session_factory):
    """be2169d (13/11 retail_044): one JEV ranking failure no longer fails the whole turn; the local ranking every
    JEV-off run uses ranks the passages, with the relevance gate on the cosine scale, and the trace says so."""
    jev_chat.provider.fail_at = "jev_rerank_chunks"
    result = await ask(jev_chat)
    assert result["status"] != "error" and result.get("error_code") != "jev_unavailable"
    async with session_factory() as session:
        nodes = set(await session.scalars(select(AITrace.node_name).where(AITrace.trace_id == result["trace_id"])))
    assert "jev_rerank_fallback" in nodes


async def test_chat_deadline_is_visible_to_the_http_caller(jev_chat):
    jev_chat.provider.slow_at = "jev_route_and_guard"
    jev_chat.settings.chat_deadline_seconds = 0.02
    result = await ask(jev_chat)
    assert result["status"] == "error" and result["error_code"] == "deadline_exceeded"
    assert result["citations"] == [] and jev_chat.gateway.calls == []


async def test_rejected_claims_reach_expert_review_without_publishing_draft(jev_chat):
    jev_chat.provider.bad_claims = {1}
    result = await ask(jev_chat)
    assert result["status"] == "insufficient_evidence" and result["needs_expert"] is True
    assert result["citations"] == [] and "600" not in result["answer"]
    assert sum(c["task"] == "answer" for c in jev_chat.gateway.calls) == 2
    history = (await jev_chat.client.get("/ai/chat/jev-api")).json()
    assert history["status"] == "pending_expert"
    review = await jev_chat.client.post(
        "/ai/chat/jev-api/expert-review",
        json={"message_id": result["message_id"], "approved": False, "reason": "Cần tra cứu thêm."},
    )
    assert review.status_code == 200 and review.json()["status"] == "active"
    history = (await jev_chat.client.get("/ai/chat/jev-api")).json()
    assert history["messages"][-1]["review_status"] == "rejected"


async def test_scope_refusal_does_not_generate_an_answer(jev_chat):
    jev_chat.provider.scope = 0.1
    result = await ask(jev_chat, "Dự báo thời tiết ngày mai?")
    assert result["status"] == "out_of_scope" and result["citations"] == []
    assert jev_chat.gateway.calls == []
