"""Local device/batch choices must be explicit, cached separately and bound into evaluation controls."""

import sys
from types import SimpleNamespace

from app.config import Settings
from app.infrastructure.llm.reranker import CrossEncoderReranker, get_reranker


async def test_cpu_reranker_uses_bounded_batches_without_loading_a_real_model(monkeypatch):
    seen = {}

    class FakeModel:
        def __init__(self, name, **kw):
            seen.update(name=name, **kw)

        def predict(self, pairs, batch_size, processing_kwargs):
            seen.update(n=len(pairs), batch_size=batch_size)
            seen["processing_kwargs"] = processing_kwargs
            return [0.5] * len(pairs)

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(CrossEncoder=FakeModel))
    scores = await CrossEncoderReranker("synthetic", "cpu").score("question", ["source"] * 20)
    assert scores == [0.5] * 20
    assert seen == {
        "name": "synthetic",
        "max_length": 512,
        "device": "cpu",
        "n": 20,
        "batch_size": 2,
        "model_kwargs": {"attn_implementation": "sdpa"},
        "processing_kwargs": {"text": {"max_length": 512, "truncation": True}},
    }


def test_device_change_has_a_distinct_cached_model_and_manifest():
    from tests.eval.manifest import replay_manifest

    cpu = Settings(_env_file=None, reranker_model="synthetic-cache", reranker_device="cpu")
    cuda = cpu.model_copy(update={"reranker_device": "cuda"})
    assert get_reranker(cpu) is not get_reranker(cuda)
    left = replay_manifest([], ["v4"], "dev", None, cpu)
    right = replay_manifest([], ["v4"], "dev", None, cuda)
    assert left["settings"]["reranker_device"] == "cpu" and left["sha256"] != right["sha256"]


async def test_cuda_loads_cpu_then_halves_before_moving_weights(monkeypatch):
    import torch

    seen = []

    class FakeModel:
        def __init__(self, name, **kw):
            seen.append(("load", kw["device"]))

        def half(self):
            seen.append(("half",))
            return self

        def to(self, device):
            seen.append(("move", device))
            return self

        def predict(self, pairs, batch_size, processing_kwargs):
            assert batch_size == 8 and processing_kwargs["text"]["truncation"] is True
            return [0.7]

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(CrossEncoder=FakeModel))
    monkeypatch.setattr(torch.cuda, "empty_cache", lambda: None)
    reranker = CrossEncoderReranker("synthetic", "cuda")
    assert await reranker.score("q", ["s"]) == [0.7]
    assert seen == [("load", "cpu"), ("half",), ("move", "cuda")]
    assert reranker.runtime["dtype"] == "float16"
