"""Shared fixtures: test settings, fake Redis, fake LLM gateway / embedding, OpenRouter response builders."""

import json
import re
import time
from pathlib import PurePosixPath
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


def all_claims_supported(user: str) -> dict:
    """An explicit complete verdict for each numbered claim in the checker input."""
    claims = user.split("DANH SÁCH NHẬN ĐỊNH (ID do hệ thống gán):\n")[-1].split("\n\nCÁC ĐOẠN")[0]
    return {
        "checked_claims": [int(n) for n in re.findall(r"^(\d+)\. ", claims, re.MULTILINE)],
        "unsupported_claims": [], "unsupported": [], "unsupported_caveats": [],
        "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": [],
    }


class FakeLLMGateway:
    """Returns canned structured outputs per task; records calls for assertions."""

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        # the citation-support check passes unless a test says otherwise
        self.responses: dict[str, Any] = {
            "verify": all_claims_supported,
            "missing_info": {"needs_clarification": False},
            **(responses or {}),
        }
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
        images: list[bytes] | None = None,
    ) -> BaseModel:
        self.calls.append({"task": task, "system": system, "user": user, "schema": schema.__name__,
                           "images": list(images or [])})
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

    async def stream_text(
        self,
        task: str,
        system: str,
        user: str,
        on_delta,
        trace: TraceContext | None = None,
        node_name: str | None = None,
        prompt_version: str | None = None,
        temperature: float = 0.2,
    ) -> str:
        """Hands over the pieces in responses[f"{task}_stream"] (default two); an exception there is raised after
        the pieces before it, like a stream that broke."""
        self.calls.append({"task": task, "system": system, "user": user, "schema": "stream"})
        pieces = self.responses.get(f"{task}_stream", ["Chào ", "anh!"])
        if isinstance(pieces, Exception):
            raise pieces
        for item in pieces:
            if isinstance(item, Exception):
                raise item
            on_delta(item)
        if trace is not None:
            trace.record(node_name or task, time.perf_counter(), model_name=f"fake/{task}",
                         prompt_version=prompt_version, output_tokens=10)
        return "".join(pieces)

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


class FakeIdempotencyStore:
    """In-memory IdempotencyStore with the same state machine as the SQL store."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], dict] = {}

    async def claim(self, principal, key, request_hash, now, expires_at, stale_before):
        from app.modules.tax_qa.application.idempotency import Claim

        row = self.rows.get((principal, key))
        if row and row["expires_at"] <= now:
            row = None
        if row is None or (
            row["status"] == "running" and row["created_at"] < stale_before and row["hash"] == request_hash
        ):
            self.rows[(principal, key)] = {
                "hash": request_hash, "status": "running", "created_at": now, "expires_at": expires_at
            }
            return Claim("new")
        if row["hash"] != request_hash:
            return Claim("mismatch")
        return Claim("done", row["response"]) if row["status"] == "done" else Claim("running")

    async def complete(self, principal, key, message_id, response):
        self.rows[(principal, key)].update(status="done", message_id=message_id, response=response)

    async def release(self, principal, key):
        if self.rows.get((principal, key), {}).get("status") == "running":
            del self.rows[(principal, key)]


async def add_idempotency_key(request) -> None:
    """httpx request hook: a fresh Idempotency-Key per chat submission, as the platform FE sends."""
    from uuid import uuid4

    if request.method == "POST" and request.url.path == "/ai/chat" and "idempotency-key" not in request.headers:
        request.headers["Idempotency-Key"] = str(uuid4())

class FakeObjectStorage:
    """In-memory MinIO stand-in. `fail_delete` simulates an object store error on delete."""

    def __init__(self, fail_delete: bool = False) -> None:
        self.objects: dict[str, bytes] = {}
        self.deleted: list[str] = []
        self.fail_delete = fail_delete

    async def put(self, key: str, content: bytes) -> None:
        self.objects[key] = content

    async def get(self, key: str, max_bytes: int) -> bytes | None:
        return self.objects.get(key)

    async def delete(self, key: str) -> None:
        if self.fail_delete:
            raise OSError("object store unavailable")
        self.deleted.append(key)
        self.objects.pop(key, None)

    def downloader(self):
        async def download(key, dest):
            target = dest / PurePosixPath(key).name
            target.write_bytes(self.objects[key])
            return target

        return download


class RecordingCorpusEvents:
    def __init__(self) -> None:
        self.payloads: list[dict] = []

    async def corpus_changed(self, payload: dict, trace_id: str | None = None) -> dict:
        self.payloads.append(payload)
        return {"event_type": "legal.corpus_changed", "payload": payload}
