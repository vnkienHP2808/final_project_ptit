"""Warmup must run the local model even on a cache hit; startup never buys remote inference."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI

from app.config import Settings
from app.entrypoints import lifespan as startup
from app.infrastructure.llm.embedding import EmbeddingService
from app.shared.tracing import TraceContext, timed_phase, trace_scope
from tests.unit.test_embedding_local import FakeSentenceTransformer


async def test_warmup_bypasses_cached_vectors_and_reuses_one_loaded_model(fake_redis):
    settings = Settings(_env_file=None, embedding_provider="local", embedding_device="cpu")
    model = FakeSentenceTransformer()
    service = EmbeddingService(settings, redis=fake_redis, local_model_loader=lambda *_: model)
    text = "Tra cứu quy định thuế Việt Nam."
    await service.embed_query(text)
    assert len(model.calls) == 1
    await service.warmup()
    assert len(model.calls) == 2  # Cache hit must not pretend a newly started process loaded its model.
    await service.embed_query(text)
    assert len(model.calls) == 2


async def test_remote_embedding_warmup_is_free():
    service = EmbeddingService(Settings(_env_file=None, embedding_provider="openrouter", openrouter_api_key="fake"))
    service.backend.embed = AsyncMock(side_effect=AssertionError("must not call remote provider"))
    await service.warmup()
    service.backend.embed.assert_not_awaited()


@pytest.mark.parametrize(
    "provider,enabled,expected_calls", [("local", True, 1), ("local", False, 0), ("openrouter", True, 0)]
)
async def test_lifespan_only_reports_local_warmed_after_actual_warmup(monkeypatch, provider, enabled, expected_calls):
    settings = Settings(_env_file=None, embedding_provider=provider, embedding_warmup_on_startup=enabled)
    embedder = SimpleNamespace(warmup=AsyncMock())
    monkeypatch.setattr(startup, "get_settings", lambda: settings)
    monkeypatch.setattr(startup, "get_embedding_service", lambda: embedder)
    application = FastAPI()
    async with startup.lifespan(application):
        assert application.state.embedding_ready is bool(expected_calls)
        assert embedder.warmup.await_count == expected_calls
    assert application.state.embedding_ready is False


async def test_failed_warmup_does_not_accept_requests_as_ready(monkeypatch):
    monkeypatch.setattr(startup, "get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(
        startup, "get_embedding_service", lambda: SimpleNamespace(warmup=AsyncMock(side_effect=RuntimeError()))
    )
    application = FastAPI()
    with pytest.raises(RuntimeError):
        async with startup.lifespan(application):
            pytest.fail("startup must not complete")
    assert application.state.embedding_ready is False


async def test_timed_phases_record_cancellation_and_keep_concurrent_requests_isolated():
    traces = [TraceContext(), TraceContext()]
    entered = asyncio.Event()

    async def blocked():
        with trace_scope(traces[0]), timed_phase("retrieval_sql"):
            entered.set()
            await asyncio.Event().wait()

    task = asyncio.create_task(blocked())
    await entered.wait()
    with trace_scope(traces[1]), timed_phase("other_request"):
        pass
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert [(e.node_name, e.output_excerpt) for e in traces[0].events] == [("retrieval_sql", "cancelled")]
    assert [e.node_name for e in traces[1].events] == ["other_request"]


async def test_readiness_does_not_treat_liveness_as_a_loaded_model(monkeypatch):
    import httpx

    from app import main

    monkeypatch.setattr(main, "settings", Settings(_env_file=None, embedding_provider="local"))
    monkeypatch.setattr(main.app.state, "embedding_ready", False, raising=False)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
        assert (await client.get("/health")).status_code == 200
        assert (await client.get("/ready")).status_code == 503
        main.app.state.embedding_ready = True
        ready = await client.get("/ready")
        assert ready.status_code == 200 and ready.json()["local_model_warmed"] is True


async def test_hybrid_retrieval_does_not_compute_the_rewritten_vector_twice_without_cache():
    from app.modules.tax_qa.retrieval import RetrievalService
    from tests.conftest import FakeEmbeddingService

    embedder = FakeEmbeddingService()
    repository = SimpleNamespace(search=AsyncMock(return_value=[]))
    retrieval = RetrievalService(repository, embedder, settings=Settings(_env_file=None))
    await retrieval.hybrid_search("rewritten task", [], alt_query="original task")
    assert embedder.calls == [["rewritten task"], ["original task"]]
    assert repository.search.await_count == 2
    args = repository.search.await_args_list
    assert args[0].args[2] == args[1].args[3]  # Similarity gate always uses the rewritten vector.
