"""Local cross-encoder reranker (bge-reranker-v2-m3). Optional: install with `uv sync --extra rerank`
and set RERANKER_ENABLED=true. The model is loaded lazily on first use and runs in a worker thread.
"""

import threading
from functools import lru_cache

from app.config import Settings, get_settings
from app.infrastructure.llm.local_inference import run_local_inference


class CrossEncoderReranker:
    def __init__(self, model_name: str, device: str = "auto") -> None:
        self.model_name = model_name
        self.device = device
        self.runtime = {}
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        with self._lock:
            if self._model is None:
                from sentence_transformers import CrossEncoder  # heavy import, only when enabled

                from app.infrastructure.llm.embedding import resolve_device

                device = resolve_device(self.device)
                # Load on CPU first: never put a transient full-precision second model on the 4 GB GPU.
                model = CrossEncoder(
                    self.model_name, max_length=512, device="cpu", model_kwargs={"attn_implementation": "sdpa"}
                )
                if device.startswith("cuda"):
                    import torch

                    torch.cuda.empty_cache()
                    model.half().to(device)
                self._model = model
                self.runtime = {
                    "device": device,
                    "dtype": "float16" if device.startswith("cuda") else "float32",
                    "attention": "sdpa",
                    "batch_size": 8 if device.startswith("cuda") else 2,
                    "max_length": 512,
                }
        return self._model

    def _predict(self, query: str, texts: list[str]) -> list[float]:
        model = self._load()
        cuda = self.runtime["device"].startswith("cuda")
        if cuda:
            import torch

            torch.cuda.empty_cache()
        try:
            scores = model.predict(
                [(query, text) for text in texts],
                batch_size=self.runtime["batch_size"],
                processing_kwargs={"text": {"max_length": 512, "truncation": True}},
            )
        finally:
            if cuda:
                torch.cuda.empty_cache()
        return [float(s) for s in scores]

    async def score(self, query: str, texts: list[str]) -> list[float]:
        return await run_local_inference(self._predict, query, texts)


@lru_cache
def _cached(model_name: str, device: str) -> CrossEncoderReranker:
    return CrossEncoderReranker(model_name, device)


def get_reranker(settings: Settings | None = None) -> CrossEncoderReranker | None:
    settings = settings or get_settings()
    return _cached(settings.reranker_model, settings.reranker_device) if settings.reranker_enabled else None
