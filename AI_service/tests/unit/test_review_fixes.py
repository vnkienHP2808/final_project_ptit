"""Reproductions of the final-review findings (unit level)."""

import asyncio
import json

import httpx
import pytest
import respx
from fakeredis import aioredis as fakeredis_aio

from app.config import Settings, validate_settings
from app.graphs.tax_qa.graph import TaxQADeps, run_tax_qa
from app.graphs.tax_qa.schemas import AnswerResult, IntentResult, RewriteResult
from app.services.embedding import EmbeddingError, EmbeddingService
from app.services.ingestion.chunk import chunk_articles
from app.services.ingestion.clean import clean_legal_text
from app.services.ingestion.structure import parse_structure
from app.services.llm_gateway import LLMError, LLMGateway
from app.tracing import TraceContext
from tests.conftest import TEST_BASE_URL, FakeLLMGateway, chat_completion_json, embedding_json
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, request, retrieved

# --------------------------------------------------------------------------- #1 chunker token limit


def test_long_article_body_does_not_break_token_limit_or_duplicate_text() -> None:
    body = " ".join(f"Câu mở đầu số {i} quy định chung về phạm vi áp dụng thuế giá trị gia tăng." for i in range(220))
    doc = parse_structure(f"Điều 1. Phạm vi\n{body}\n1. Khoản một ngắn.\n2. Khoản hai ngắn.")
    children = [c for c in chunk_articles(doc, min_tokens=500, max_tokens=1000) if c.level == "khoan"]
    assert all(c.token_count <= 1000 for c in children), [c.token_count for c in children]
    total_child_tokens = sum(c.token_count for c in children)
    parent_tokens = next(c for c in chunk_articles(doc, 500, 1000) if c.level == "dieu").token_count
    assert total_child_tokens < parent_tokens * 1.3  # no copy of the body in every child
    assert any("Khoản một ngắn" in c.content for c in children)


# --------------------------------------------------------------------------- #2 heading false positives


def test_sentence_starting_with_muc_or_chuong_does_not_close_the_article() -> None:
    doc = parse_structure("Điều 3. Sửa đổi\nNội dung\nMục 2 Chương II được bãi bỏ.\n1. Khoản sau đó vẫn còn.")
    article = doc.articles[0]
    assert "Mục 2 Chương II được bãi bỏ." in article.body
    assert [c.number for c in article.clauses] == ["1"]


def test_real_headings_still_parse() -> None:
    doc = parse_structure("Chương II\nTHUẾ SUẤT\nMục 1. CÁC MỨC THUẾ SUẤT\nĐiều 3. Thuế suất\n1. Nội dung.")
    assert doc.articles[0].chapter == "Chương II. THUẾ SUẤT"
    assert doc.articles[0].section == "Mục 1. CÁC MỨC THUẾ SUẤT"


# --------------------------------------------------------------------------- #3 cleaner vs points


def test_cleaner_keeps_points_on_their_own_lines() -> None:
    cleaned = clean_legal_text("1. Các hàng hóa sau\na) Sản phẩm trồng trọt\nb) Sản phẩm chăn nuôi\nđ) Muối")
    assert cleaned.splitlines() == ["1. Các hàng hóa sau", "a) Sản phẩm trồng trọt", "b) Sản phẩm chăn nuôi", "đ) Muối"]


# --------------------------------------------------------------------------- #5 embeddings fail soft


@respx.mock
async def test_embedding_network_failure_is_retried_then_raised_as_llm_error(settings, openai_client) -> None:
    route = respx.post(f"{TEST_BASE_URL}/embeddings").mock(side_effect=httpx.ConnectError("boom"))
    service = EmbeddingService(settings=settings, client=openai_client, backoff_base=0.0)
    with pytest.raises(EmbeddingError) as exc:
        await service.embed_batch(["x"])
    assert isinstance(exc.value, LLMError)
    assert route.call_count == settings.llm_max_retries + 1


@respx.mock
async def test_embedding_cache_outage_is_best_effort(settings, openai_client) -> None:
    class BrokenRedis(fakeredis_aio.FakeRedis):
        async def mget(self, *args, **kwargs):
            raise ConnectionError("redis down")

        async def mset(self, *args, **kwargs):
            raise ConnectionError("redis down")

    respx.post(f"{TEST_BASE_URL}/embeddings").mock(
        return_value=httpx.Response(200, json=embedding_json([[0.1] * 1024]))
    )
    service = EmbeddingService(settings=settings, client=openai_client, redis=BrokenRedis())
    assert len((await service.embed_batch(["x"]))[0]) == 1024


class FailingRetrieval(FakeRetrieval):
    async def hybrid_search(self, *args, **kwargs):
        raise EmbeddingError("embeddings unavailable")


async def test_retrieval_failure_returns_safe_answer_instead_of_raising() -> None:
    deps = TaxQADeps(gateway=base_gateway(), retrieval=FailingRetrieval([]), settings=Settings(_env_file=None))
    result = await run_tax_qa(request(), deps)
    assert "không thể" in result["answer"].lower()
    assert result["citations"] == []


# --------------------------------------------------------------------------- #6 overall deadline


async def test_chat_has_an_overall_deadline() -> None:
    class SlowGateway(FakeLLMGateway):
        async def structured_completion(self, task, *args, **kwargs):
            if task == "answer":
                await asyncio.sleep(5)
            return await super().structured_completion(task, *args, **kwargs)

    gateway = SlowGateway(base_gateway().responses)
    settings = Settings(_env_file=None, chat_deadline_seconds=0.3)
    started = asyncio.get_running_loop().time()
    result = await run_tax_qa(request(), TaxQADeps(gateway, FakeRetrieval([retrieved("a", 0.8)]), settings))
    assert asyncio.get_running_loop().time() - started < 2
    assert "không thể" in result["answer"].lower()


def test_route_timeouts_match_spec_a6_except_answer_and_rewrite() -> None:
    routes = LLMGateway(Settings(_env_file=None, openrouter_api_key="k")).routes
    # rewrite: 8 s since 08/12, 17 of 72 Luna calls took longer than 5 s (MODEL_REPLACE_20261208)
    assert routes["intent"].timeout_seconds == 5 and routes["rewrite"].timeout_seconds == 8
    assert routes["evaluate"].timeout_seconds == 90
    # Spec A.6 says 60 s for the answer, but the chat deadline is 55 s: a stalled primary would use all of it and the
    # fallback model could never run. A timeout now fails over at once, so two calls must fit inside the deadline.
    settings = Settings(_env_file=None, openrouter_api_key="k")
    assert 2 * routes["answer"].timeout_seconds <= settings.chat_deadline_seconds


# --------------------------------------------------------------------------- #10 / #11 answer text and context


async def test_citations_expose_labels_and_invalid_labels_are_removed_from_text() -> None:
    gateway = base_gateway()
    result = await run_tax_qa(
        request(), TaxQADeps(gateway, FakeRetrieval([retrieved("a", 0.8)]), Settings(_env_file=None))
    )
    assert result["citations"][0]["label"] == "C1"

    bad = AnswerResult(
        answer="Kết luận A [C1]. Kết luận B [C7].", citations=[{"label": "C7", "quote": "x"}], confidence=0.9
    )
    gateway = base_gateway(answer=[bad, bad.model_copy()])
    result = await run_tax_qa(
        request(), TaxQADeps(gateway, FakeRetrieval([retrieved("a", 0.8)]), Settings(_env_file=None))
    )
    assert "[C7]" not in result["answer"]


async def test_answer_prompt_includes_the_rewritten_query() -> None:
    gateway = base_gateway(rewrite=RewriteResult(query="thuế suất GTGT dịch vụ cấp tín dụng", keywords=["tín dụng"]))
    await run_tax_qa(
        {**request("Còn cái đó thì sao?"), "history": [{"role": "user", "content": "Dịch vụ cấp tín dụng?"}]},
        TaxQADeps(gateway, FakeRetrieval([retrieved("a", 0.8)]), Settings(_env_file=None)),
    )
    answer_prompt = next(c for c in gateway.calls if c["task"] == "answer")["user"]
    assert "thuế suất GTGT dịch vụ cấp tín dụng" in answer_prompt


# --------------------------------------------------------------------------- #13 cost


@respx.mock
async def test_gateway_records_provider_cost(gateway) -> None:
    payload = chat_completion_json('{"intent": "tax_question", "confidence": 1}')
    payload["usage"]["cost"] = 0.0012
    route = respx.post(f"{TEST_BASE_URL}/chat/completions").mock(return_value=httpx.Response(200, json=payload))
    trace = TraceContext()
    await gateway.structured_completion("intent", "s", "u", IntentResult, trace=trace)
    assert json.loads(route.calls[0].request.read())["usage"] == {"include": True}
    assert trace.events[0].estimated_cost == pytest.approx(0.0012)


# --------------------------------------------------------------------------- #14 default secret


def test_default_jwt_secret_is_rejected_outside_development() -> None:
    with pytest.raises(ValueError):
        validate_settings(Settings(_env_file=None, app_env="production", internal_jwt_secret="change-me"))
    with pytest.raises(ValueError):
        validate_settings(Settings(_env_file=None, app_env="production", internal_jwt_secret="short"))
    validate_settings(Settings(_env_file=None, app_env="production", internal_jwt_secret="x" * 32))
    validate_settings(Settings(_env_file=None, app_env="development", internal_jwt_secret="change-me"))


# --------------------------------------------------------------------------- #8 worker resilience


async def test_worker_message_handling_survives_malformed_and_failing_messages(monkeypatch) -> None:
    import app.workers.consumer as consumer

    async def boom(job_id, reclaimed=False):
        raise RuntimeError("database blip")

    monkeypatch.setattr(consumer, "process_job", boom)
    assert await consumer.handle_message({}) is True  # malformed: acknowledge and drop
    assert await consumer.handle_message({"job_id": "j"}) is False  # transient failure: keep for redelivery
