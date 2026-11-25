"""Local screen that lets clear dialogue skip the paid router (plan 2026-11-13-conversation-fast-path).

A message is compared, with the embedding model the server already holds, to labelled example sentences. It is
called dialogue only when it is close to the dialogue examples AND clearly closer to them than to any business
example; anything else (a mixed greeting plus question, a short business reply, an unclear message) goes to the
router as before. The examples are data, not a keyword list.
"""

import asyncio
import json
from pathlib import Path
from typing import Protocol

from app.config import Settings

EXAMPLES = Path(__file__).resolve().parents[3] / "data" / "conversation_examples.v1.json"


def load_examples(path: Path = EXAMPLES) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("conversation") or not data.get("business"):
        raise ValueError("conversation examples need both labels")
    return data


def cosine(a: list[float], b: list[float]) -> float:
    # The local model returns unit vectors (normalize_embeddings=True); a remote one may not.
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5)
    return dot / norm if norm else 0.0


def nearest(vector: list[float], examples: list[list[float]], k: int) -> float:
    scores = sorted((cosine(vector, e) for e in examples), reverse=True)[:k]
    return sum(scores) / len(scores)


class BatchEmbedder(Protocol):
    async def embed_query(self, text: str) -> list[float]: ...
    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


class ConversationScreen:
    def __init__(self, embedder: BatchEmbedder, settings: Settings, examples: dict | None = None) -> None:
        self.embedder, self.settings = embedder, settings
        self.examples = examples or load_examples()
        self._vectors: dict[str, list[list[float]]] | None = None
        self._lock = asyncio.Lock()

    async def vectors(self) -> dict[str, list[list[float]]]:
        if self._vectors is None:
            async with self._lock:
                if self._vectors is None:
                    self._vectors = {label: await self.embedder.embed_batch(self.examples[label])
                                     for label in ("conversation", "business")}
        return self._vectors

    async def screen(self, question: str) -> dict:
        examples = await self.vectors()
        vector = await self.embedder.embed_query(question.strip())
        k = self.settings.conversation_screen_neighbours
        dialogue = nearest(vector, examples["conversation"], k)
        business = nearest(vector, examples["business"], k)
        return {
            "dialogue": round(dialogue, 4), "business": round(business, 4), "margin": round(dialogue - business, 4),
            "dialogue_only": (dialogue >= self.settings.conversation_screen_min_similarity
                              and dialogue - business >= self.settings.conversation_screen_min_margin),
            "examples": self.examples.get("version"),
        }
