"""Local cross-encoder reranker (bge-reranker-v2-m3). Optional: install with `uv sync --extra rerank`
and set RERANKER_ENABLED=true. The model is loaded lazily on first use and runs in a worker thread.
"""

import asyncio
import threading
from functools import lru_cache

from app.config import Settings, get_settings


class CrossEncoderReranker:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        with self._lock:
            if self._model is None:
                from sentence_transformers import CrossEncoder  # heavy import, only when enabled

                self._model = CrossEncoder(self.model_name, max_length=512)
        return self._model

    def _predict(self, query: str, texts: list[str]) -> list[float]:
        model = self._load()
        scores = model.predict([(query, text) for text in texts])
        return [float(s) for s in scores]

    async def score(self, query: str, texts: list[str]) -> list[float]:
        return await asyncio.to_thread(self._predict, query, texts)


@lru_cache
def _cached(model_name: str) -> CrossEncoderReranker:
    return CrossEncoderReranker(model_name)


def get_reranker(settings: Settings | None = None) -> CrossEncoderReranker | None:
    settings = settings or get_settings()
    return _cached(settings.reranker_model) if settings.reranker_enabled else None
