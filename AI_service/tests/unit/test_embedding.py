import math

import httpx
import pytest
import respx

from app.services.embedding import EmbeddingError, EmbeddingService
from tests.conftest import TEST_BASE_URL, embedding_json

EMB_URL = f"{TEST_BASE_URL}/embeddings"


def unit(vector: list[float]) -> float:
    return math.sqrt(sum(x * x for x in vector))


@respx.mock
async def test_embeddings_are_cached_by_content_hash(settings, openai_client, fake_redis) -> None:
    vec = [0.5] * 1024
    route = respx.post(EMB_URL).mock(return_value=httpx.Response(200, json=embedding_json([vec])))
    service = EmbeddingService(settings=settings, client=openai_client, redis=fake_redis)

    first = await service.embed_batch(["Điều 1. Phạm vi"])
    second = await service.embed_batch(["Điều 1. Phạm vi"])

    assert route.call_count == 1
    assert first == second
    assert len(first[0]) == 1024


@respx.mock
async def test_oversized_vectors_are_truncated_and_normalized(settings, openai_client) -> None:
    raw = [1.0] * 3072
    respx.post(EMB_URL).mock(return_value=httpx.Response(200, json=embedding_json([raw])))
    service = EmbeddingService(settings=settings, client=openai_client)

    [vector] = await service.embed_batch(["x"])

    assert len(vector) == 1024
    assert abs(unit(vector) - 1.0) < 1e-6


@respx.mock
async def test_requests_dimensions_parameter_and_batches(settings, openai_client) -> None:
    def responder(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.read())
        assert body["dimensions"] == 1024
        return httpx.Response(200, json=embedding_json([[0.1] * 1024 for _ in body["input"]]))

    route = respx.post(EMB_URL).mock(side_effect=responder)
    service = EmbeddingService(settings=settings, client=openai_client)

    vectors = await service.embed_batch([f"t{i}" for i in range(9)])

    assert len(vectors) == 9
    assert route.call_count == 3  # batch size 4 -> 4 + 4 + 1


@respx.mock
async def test_network_failure_propagates(settings, openai_client) -> None:
    respx.post(EMB_URL).mock(side_effect=httpx.ConnectError("boom"))
    service = EmbeddingService(settings=settings, client=openai_client, backoff_base=0.0)
    with pytest.raises(EmbeddingError):
        await service.embed_batch(["x"])


def test_fit_dimension_rejects_short_vectors() -> None:
    with pytest.raises(ValueError):
        EmbeddingService.fit_dimension([1.0, 2.0], 1024)
