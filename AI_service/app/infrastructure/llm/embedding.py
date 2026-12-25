"""Embedding Service with two interchangeable backends, fixed 1024 dimensions for pgvector.

- local (default): a sentence-transformers model in-process, BAAI/bge-m3 by default. Nothing leaves the machine.
- openrouter: OpenAI-compatible embeddings API (MODEL_EMBEDDING, e.g. openai/text-embedding-3-large).

Shared by both: content-hash cache in Redis (best effort, keyed by model), batching, and every failure raised as
EmbeddingError so callers can fall back safely. `model_name` identifies the vector space; it is stored with each
chunk so vectors of different models are never compared.
"""

import asyncio
import hashlib
import json
import logging
import math
import threading
import time
from collections.abc import Callable
from functools import partial
from typing import Any, Protocol

from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI, RateLimitError
from redis.asyncio import Redis

from app.config import Settings, get_settings
from app.infrastructure.llm.gateway import RETRYABLE_STATUS, LLMError, make_client
from app.infrastructure.llm.local_inference import run_local_inference
from app.shared.tracing import timed_phase

log = logging.getLogger(__name__)

EMBEDDING_TIMEOUT_SECONDS = 30  # spec Phụ lục A.6
CACHE_PAUSE_SECONDS = 30.0  # after a Redis failure, go without the cache this long instead of waiting on every call
LocalModelLoader = Callable[[str, str, int], Any]


class EmbeddingError(LLMError):
    """Embeddings could not be computed (provider down, bad key, model missing, timeouts)."""


def resolve_device(requested: str, cuda_available: bool | None = None) -> str:
    if requested != "auto":
        return requested
    if cuda_available is None:
        try:
            import torch

            cuda_available = torch.cuda.is_available()
        except ImportError:
            cuda_available = False
    return "cuda" if cuda_available else "cpu"


def load_sentence_transformer(name: str, device: str, max_length: int, *, local_files_only: bool = True) -> Any:
    from sentence_transformers import SentenceTransformer  # heavy import, only for the local backend

    model = SentenceTransformer(name, device=device, local_files_only=local_files_only)
    model.max_seq_length = max_length
    if device.startswith("cuda"):
        model.half()  # fp16 keeps bge-m3 at ~1.1 GB, fits a 4 GB GPU
    return model


def fit_dimension(vector: list[float], dim: int) -> list[float]:
    """Matryoshka truncation: keep the first `dim` components and re-normalize to unit length."""
    if len(vector) < dim:
        raise ValueError(f"embedding has {len(vector)} dims, expected at least {dim}")
    head = vector[:dim]
    norm = math.sqrt(sum(x * x for x in head))
    return [x / norm for x in head] if norm > 0 else head


class _Backend(Protocol):
    name: str

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class _LocalBackend:
    def __init__(self, settings: Settings, loader: LocalModelLoader | None) -> None:
        self.settings = settings
        self.name = settings.local_embedding_model
        self.loader = loader or partial(load_sentence_transformer, local_files_only=settings.local_embedding_files_only)
        self._model: Any = None
        self._lock = threading.Lock()

    def _load(self) -> Any:
        with self._lock:
            if self._model is None:
                device = resolve_device(self.settings.embedding_device)
                try:
                    with timed_phase("embedding_model_load", model_name=self.name):
                        self._model = self.loader(self.name, device, self.settings.local_embedding_max_length)
                except (ImportError, OSError, ValueError, RuntimeError) as exc:
                    raise EmbeddingError(
                        f"local embedding model {self.name} unavailable ({exc}); "
                        "install the local extra with `uv sync --extra local` or set EMBEDDING_PROVIDER=openrouter"
                    ) from exc
                log.info("loaded local embedding model %s on %s", self.name, device)
        return self._model

    def _encode(self, texts: list[str]) -> list[list[float]]:
        model = self._load()
        try:
            with timed_phase("embedding_encode", model_name=self.name):
                matrix = model.encode(
                    texts,
                    batch_size=self.settings.local_embedding_batch_size,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
        except (RuntimeError, ValueError) as exc:  # e.g. out of memory
            raise EmbeddingError(f"local embedding failed: {exc}") from exc
        vectors = [list(map(float, row)) for row in matrix]
        dim = self.settings.embedding_dim
        if vectors and len(vectors[0]) != dim:
            raise EmbeddingError(
                f"local model {self.name} produces {len(vectors[0])}-dim vectors, but the index expects {dim}"
            )
        return vectors

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return await run_local_inference(self._encode, texts)


class _OpenRouterBackend:
    def __init__(
        self, settings: Settings, client: AsyncOpenAI | None, request_dimensions: bool, backoff_base: float
    ) -> None:
        self.settings = settings
        self.name = settings.model_embedding
        self.client = client or make_client(settings)
        self.request_dimensions = request_dimensions
        self.backoff_base = backoff_base
        self._warned_dimension = False

    async def embed(self, texts: list[str]) -> list[list[float]]:
        dim = self.settings.embedding_dim
        kwargs = {"model": self.name, "input": texts, "encoding_format": "float", "timeout": EMBEDDING_TIMEOUT_SECONDS}
        if self.request_dimensions:
            kwargs["dimensions"] = dim
        last_error: Exception | None = None
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                response = await self.client.embeddings.create(**kwargs)
                break
            except (APITimeoutError, APIConnectionError, RateLimitError) as exc:
                last_error = exc
            except APIStatusError as exc:
                if exc.status_code not in RETRYABLE_STATUS:
                    raise EmbeddingError(f"embedding request rejected: {exc}") from exc
                last_error = exc
            if attempt < self.settings.llm_max_retries:
                await asyncio.sleep(self.backoff_base * (2**attempt))
        else:
            raise EmbeddingError(f"embedding provider unavailable: {last_error}") from last_error

        vectors: list[list[float]] = []
        for item in sorted(response.data, key=lambda d: d.index):
            vec = list(item.embedding)
            if len(vec) != dim:
                if not self._warned_dimension:
                    log.warning("embedding model %s returned %d dims; truncating to %d", self.name, len(vec), dim)
                    self._warned_dimension = True
                vec = fit_dimension(vec, dim)
            vectors.append(vec)
        return vectors


class EmbeddingService:
    def __init__(
        self,
        settings: Settings | None = None,
        client: AsyncOpenAI | None = None,
        redis: Redis | None = None,
        request_dimensions: bool = True,
        backoff_base: float = 0.5,
        local_model_loader: LocalModelLoader | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.redis = redis
        self._cache_paused_until = 0.0
        self.backend: _Backend
        if self.settings.embedding_provider == "local":
            self.backend = _LocalBackend(self.settings, local_model_loader)
        else:
            self.backend = _OpenRouterBackend(self.settings, client, request_dimensions, backoff_base)

    @property
    def model_name(self) -> str:
        return self.backend.name

    @staticmethod
    def cache_key(model: str, text: str, dim: int = 1024) -> str:
        digest = hashlib.sha256(f"{model}\n{dim}\n{text}".encode()).hexdigest()
        return f"emb:{digest}"

    fit_dimension = staticmethod(fit_dimension)

    async def warmup(self) -> None:
        """Exercise the actual local model even if Redis already contains the warmup vector.

        Never call a paid embedding provider as a side effect of starting the API.
        """
        if self.settings.embedding_provider == "local":
            with timed_phase("embedding_warmup", model_name=self.model_name):
                await self.backend.embed(["Tra cứu quy định thuế Việt Nam."])

    async def embed_query(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        dim = self.settings.embedding_dim
        keys = [self.cache_key(self.model_name, t, dim) for t in texts]
        results: list[list[float] | None] = [None] * len(texts)

        for i, raw in enumerate(await self._cache_get(keys)):
            if raw:
                results[i] = json.loads(raw)

        missing = [i for i, r in enumerate(results) if r is None]
        batch_size = self.settings.embedding_batch_size
        for start in range(0, len(missing), batch_size):
            indices = missing[start : start + batch_size]
            vectors = await self.backend.embed([texts[i] for i in indices])
            for i, vec in zip(indices, vectors, strict=True):
                results[i] = vec
            await self._cache_set({keys[i]: json.dumps(results[i]) for i in indices})

        return [r for r in results if r is not None]

    async def _cache_get(self, keys: list[str]) -> list:
        if self.redis is None or self._cache_paused():
            return [None] * len(keys)
        try:
            return await self.redis.mget(keys)
        except Exception as exc:  # the cache is an optimisation; never fail a request because of it
            self._pause_cache("read", exc)
            return [None] * len(keys)

    async def _cache_set(self, mapping: dict[str, str]) -> None:
        if self.redis is None or not mapping or self._cache_paused():
            return
        try:
            await self.redis.mset(mapping)
        except Exception as exc:
            self._pause_cache("write", exc)

    def _cache_paused(self) -> bool:
        return time.monotonic() < self._cache_paused_until

    def _pause_cache(self, action: str, exc: Exception) -> None:
        self._cache_paused_until = time.monotonic() + CACHE_PAUSE_SECONDS
        log.warning("embedding cache %s failed, cache off for %.0fs: %s", action, CACHE_PAUSE_SECONDS, exc)
