"""Redis clients give up quickly when Redis is slow or hung (a server that accepts the connection and never answers),
so an answer loses only the embedding cache instead of waiting for the OS; the job worker's blocking read keeps its
block time."""

import asyncio
import time
from types import SimpleNamespace

import httpx
import pytest
import respx
from fakeredis import aioredis as fakeredis_aio
from redis.exceptions import TimeoutError as RedisTimeoutError

import app.infrastructure.messaging.redis as redis_module
from app.config import Settings
from app.infrastructure.llm import embedding
from app.infrastructure.llm.embedding import EmbeddingService
from app.workers import consumer
from tests.conftest import TEST_BASE_URL, embedding_json


@pytest.fixture
async def silent_redis():
    """A TCP server that accepts connections and never replies; each handler ends when its client hangs up."""

    async def hold(reader, writer):
        await reader.read()
        writer.close()

    server = await asyncio.start_server(hold, "127.0.0.1", 0)
    yield f"redis://127.0.0.1:{server.sockets[0].getsockname()[1]}/0"
    server.close()


def client_for(monkeypatch, url: str, command_timeout: float = 0.2):
    settings = Settings(_env_file=None, redis_url=url, redis_command_timeout_s=command_timeout)
    monkeypatch.setattr(redis_module, "get_settings", lambda: settings)
    return redis_module.get_redis.__wrapped__()


def test_the_shared_client_and_the_worker_client_carry_the_timeouts(monkeypatch):
    monkeypatch.setattr(redis_module, "get_settings", lambda: Settings(_env_file=None))
    shared = redis_module.get_redis.__wrapped__().connection_pool.connection_kwargs
    assert (shared["socket_connect_timeout"], shared["socket_timeout"]) == (0.5, 1.0)
    worker = redis_module.blocking_redis(consumer.READ_BLOCK_MS).connection_pool.connection_kwargs
    assert (worker["socket_connect_timeout"], worker["socket_timeout"]) == (0.5, 6.0)  # 5 s block + 1 s


async def test_a_redis_that_never_answers_fails_within_the_command_timeout(monkeypatch, silent_redis):
    client = client_for(monkeypatch, silent_redis)
    started = time.perf_counter()
    with pytest.raises(RedisTimeoutError):
        await client.get("key")
    assert time.perf_counter() - started < 1.0
    await client.aclose()


@respx.mock
async def test_an_answer_skips_the_embedding_cache_of_a_hung_redis_quickly(monkeypatch, silent_redis, settings,
                                                                           openai_client):
    respx.post(f"{TEST_BASE_URL}/embeddings").mock(
        return_value=httpx.Response(200, json=embedding_json([[0.1] * 1024])))
    client = client_for(monkeypatch, silent_redis)
    service = EmbeddingService(settings=settings, client=openai_client, redis=client)
    started = time.perf_counter()
    assert len((await service.embed_batch(["x"]))[0]) == 1024  # the read timed out, the write was not tried
    assert time.perf_counter() - started < 1.5
    await client.aclose()


@respx.mock
async def test_after_a_failure_the_cache_is_left_alone_for_a_while_then_used_again(monkeypatch, settings,
                                                                                 openai_client):
    class FlakyRedis(fakeredis_aio.FakeRedis):
        down, calls = True, 0

        async def mget(self, *args, **kwargs):
            type(self).calls += 1
            if self.down:
                raise ConnectionError("redis down")
            return await super().mget(*args, **kwargs)

    route = respx.post(f"{TEST_BASE_URL}/embeddings").mock(
        return_value=httpx.Response(200, json=embedding_json([[0.1] * 1024])))
    now = [1000.0]
    monkeypatch.setattr(embedding, "time", SimpleNamespace(monotonic=lambda: now[0]))
    redis = FlakyRedis(decode_responses=True)
    service = EmbeddingService(settings=settings, client=openai_client, redis=redis)
    for _ in range(3):
        await service.embed_batch(["x"])
    assert redis.calls == 1 and route.call_count == 3  # one failed try, then straight to the model

    FlakyRedis.down = False
    now[0] += embedding.CACHE_PAUSE_SECONDS + 1
    await service.embed_batch(["x"])  # Redis is tried again: a miss, then the vector is stored
    await service.embed_batch(["x"])
    assert redis.calls == 3 and route.call_count == 4  # the last one came from the cache
