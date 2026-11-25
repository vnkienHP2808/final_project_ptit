"""Exercise canonical composition and real transaction adapters, with fake AI/Redis."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fakeredis import aioredis as fakeredis_aio

from app import bootstrap
from app.config import Settings
from app.infrastructure.persistence.models import ChatSession, LegalDocument
from app.modules.tax_qa.workflows.schemas import ConversationResult, IntentResult
from app.shared.errors import AccessDenied
from tests.conftest import FakeEmbeddingService, FakeLLMGateway
from tests.integration.test_ingestion_retrieval import add_document, downloader_for

pytestmark = pytest.mark.integration


async def test_canonical_chat_composition_persists_exchange_and_rolls_back_wrong_owner(session_factory, monkeypatch):
    gateway = FakeLLMGateway(
        {
            "intent": IntentResult(intent="conversation", confidence=1.0),
            "conversation": ConversationResult(route="reply", answer="Model greeting"),
        }
    )
    retrieval = SimpleNamespace(hybrid_search=AsyncMock())
    monkeypatch.setattr(bootstrap, "get_gateway", lambda: gateway)
    monkeypatch.setattr(bootstrap, "get_retrieval_service", lambda: retrieval)
    monkeypatch.setattr(bootstrap, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(bootstrap, "get_settings", lambda: Settings(_env_file=None))

    service = bootstrap.get_chat_service()
    result = await service.ask("canonical", "Hello", {"industry": "retail"}, 7)
    assert result["status"] == "answered" and result["intent"] == "conversation" and result["message_id"]
    assert [c["task"] for c in gateway.calls] == ["intent", "conversation"]
    history = await service.history("canonical", 7)
    assert [message["role"] for message in history["messages"]] == ["user", "assistant"]
    with pytest.raises(AccessDenied):
        await service.ask("canonical", "Hello", {"industry": "changed"}, 8)
    async with session_factory() as session:
        chat = await session.get(ChatSession, "canonical")
        assert chat.company_context == {"industry": "retail"}
    retrieval.hybrid_search.assert_not_awaited()


async def test_canonical_ingestion_composition_stores_chunks_then_publishes(session_factory, tmp_path, monkeypatch):
    document_id = await add_document(session_factory)
    settings = Settings(_env_file=None)
    redis = fakeredis_aio.FakeRedis(decode_responses=True)
    monkeypatch.setattr(bootstrap, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(bootstrap, "get_settings", lambda: settings)
    monkeypatch.setattr(bootstrap, "get_embedding_service", lambda: FakeEmbeddingService())
    monkeypatch.setattr(bootstrap, "get_gateway", lambda: None)
    monkeypatch.setattr(bootstrap, "get_redis", lambda: redis)
    monkeypatch.setattr(bootstrap, "download_object", downloader_for(tmp_path))
    result = await bootstrap.get_ingestion_pipeline().run(document_id)
    assert result["chunks"] > 0
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        assert document.status == "active" and document.chunk_count == result["chunks"]
    events = await redis.xrange(settings.events_stream)
    assert len(events) == 1 and events[0][1]["document_id"] == document_id
    await redis.aclose()
