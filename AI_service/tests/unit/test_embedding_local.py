"""Local (sentence-transformers) embedding backend and provider selection."""

import math

import numpy as np
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.services.embedding import EmbeddingError, EmbeddingService, resolve_device


class FakeSentenceTransformer:
    def __init__(self, dim: int = 1024) -> None:
        self.dim = dim
        self.calls: list[dict] = []

    def encode(self, texts, **kwargs):
        self.calls.append({"texts": list(texts), **kwargs})
        rows = [np.arange(1, self.dim + 1, dtype=np.float32) * (i + 1) for i in range(len(texts))]
        matrix = np.stack(rows)
        if kwargs.get("normalize_embeddings"):
            matrix = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
        return matrix


def local_settings(**overrides) -> Settings:
    fields = {"_env_file": None, "embedding_provider": "local", "local_embedding_model": "BAAI/bge-m3"}
    fields.update(overrides)
    return Settings(**fields)


def test_model_name_follows_the_configured_provider() -> None:
    assert EmbeddingService(local_settings(), local_model_loader=lambda *_: None).model_name == "BAAI/bge-m3"
    remote = Settings(_env_file=None, embedding_provider="openrouter", openrouter_api_key="k")
    assert EmbeddingService(remote).model_name == remote.model_embedding


def test_unknown_provider_is_rejected_by_configuration() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, embedding_provider="bogus")


async def test_local_backend_returns_normalized_vectors_of_the_configured_dimension() -> None:
    fake = FakeSentenceTransformer()
    loads: list[tuple] = []

    def loader(name, device, max_length):
        loads.append((name, device, max_length))
        return fake

    service = EmbeddingService(local_settings(embedding_device="cpu"), local_model_loader=loader)
    vectors = await service.embed_batch(["Điều 1. Phạm vi", "Điều 2. Đối tượng"])
    await service.embed_query("thuế suất")

    assert len(vectors) == 2 and all(len(v) == 1024 for v in vectors)
    assert all(abs(math.sqrt(sum(x * x for x in v)) - 1.0) < 1e-5 for v in vectors)
    assert loads == [("BAAI/bge-m3", "cpu", 1024)]  # loaded once, lazily
    assert fake.calls[0]["normalize_embeddings"] is True


async def test_local_backend_rejects_a_model_with_the_wrong_dimension() -> None:
    service = EmbeddingService(local_settings(), local_model_loader=lambda *_: FakeSentenceTransformer(dim=768))
    with pytest.raises(EmbeddingError, match="768"):
        await service.embed_batch(["x"])


async def test_local_model_that_cannot_be_loaded_raises_embedding_error() -> None:
    def loader(*_):
        raise ImportError("No module named 'sentence_transformers'")

    service = EmbeddingService(local_settings(), local_model_loader=loader)
    with pytest.raises(EmbeddingError, match="--extra local"):
        await service.embed_batch(["x"])


async def test_cache_is_separate_per_model(fake_redis) -> None:
    fake = FakeSentenceTransformer()
    local = EmbeddingService(local_settings(), redis=fake_redis, local_model_loader=lambda *_: fake)
    await local.embed_batch(["cùng một câu"])
    other = EmbeddingService(
        local_settings(local_embedding_model="Qwen/Qwen3-Embedding-0.6B"),
        redis=fake_redis,
        local_model_loader=lambda *_: fake,
    )
    await other.embed_batch(["cùng một câu"])
    assert len(fake.calls) == 2  # the second model must not reuse the first model's cached vector


def test_resolve_device() -> None:
    assert resolve_device("cpu", cuda_available=True) == "cpu"
    assert resolve_device("auto", cuda_available=True) == "cuda"
    assert resolve_device("auto", cuda_available=False) == "cpu"
