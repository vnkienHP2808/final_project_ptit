"""Shared fixtures: test settings, fake Redis, fake LLM gateway / embedding, OpenRouter response builders."""

import json
import time
from typing import Any

import pytest
from fakeredis import aioredis as fakeredis_aio
from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import Settings
from app.services.llm_gateway import LLMGateway
from app.tracing import TraceContext

TEST_BASE_URL = "https://openrouter.test/api/v1"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        openrouter_api_key="test-key",
        llm_base_url=TEST_BASE_URL,
        embedding_provider="openrouter",
        internal_jwt_secret="unit-secret-0123456789abcdef0123456789",
        llm_max_retries=2,
        embedding_dim=1024,
        embedding_batch_size=4,
    )


@pytest.fixture
def openai_client(settings: Settings) -> AsyncOpenAI:
    return AsyncOpenAI(base_url=settings.llm_base_url, api_key="test-key", max_retries=0)


@pytest.fixture
def gateway(settings: Settings, openai_client: AsyncOpenAI) -> LLMGateway:
    return LLMGateway(settings=settings, client=openai_client, backoff_base=0.0)


@pytest.fixture
def fake_redis():
    return fakeredis_aio.FakeRedis()


def chat_completion_json(
    content: str, model: str = "test/model", prompt_tokens: int = 10, completion_tokens: int = 5
) -> dict:
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 0,
        "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


def embedding_json(vectors: list[list[float]], model: str = "openai/text-embedding-3-large") -> dict:
    return {
        "object": "list",
        "model": model,
        "data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vectors)],
        "usage": {"prompt_tokens": 1, "total_tokens": 1},
    }


class FakeLLMGateway:
    """Returns canned structured outputs per task; records calls for assertions."""

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses: dict[str, Any] = responses or {}
        self.calls: list[dict[str, Any]] = []

    def set(self, task: str, response: Any) -> None:
        self.responses[task] = response

    async def structured_completion(
        self,
        task: str,
        system: str,
        user: str,
        schema: type[BaseModel],
        trace: TraceContext | None = None,
        node_name: str | None = None,
        prompt_version: str | None = None,
        temperature: float = 0.0,
    ) -> BaseModel:
        self.calls.append({"task": task, "system": system, "user": user, "schema": schema.__name__})
        if trace is not None:
            trace.record(
                node_name or task,
                time.perf_counter(),
                model_name=f"fake/{task}",
                prompt_version=prompt_version,
                input_tokens=max(1, len(user) // 4),
                output_tokens=10,
            )
        response = self.responses[task]
        if callable(response):
            response = response(user)
        if isinstance(response, list):
            response = response.pop(0)
        if isinstance(response, BaseModel):
            return response
        if isinstance(response, str):
            return schema.model_validate_json(response)
        return schema.model_validate(response)

    async def text_completion(self, task: str, system: str, user: str, **kwargs: Any) -> str:
        self.calls.append({"task": task, "system": system, "user": user, "schema": None})
        return str(self.responses[task])


class FakeEmbeddingService:
    """Deterministic pseudo-embeddings so retrieval tests do not touch the network."""

    def __init__(self, dim: int = 1024, model_name: str = "fake/embedding") -> None:
        self.dim = dim
        self.model_name = model_name
        self.calls: list[list[str]] = []

    def _vector(self, text: str) -> list[float]:
        seed = sum(ord(c) for c in text) or 1
        return [((seed * (i + 1)) % 97) / 97.0 for i in range(self.dim)]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vector(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]


def as_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False)
