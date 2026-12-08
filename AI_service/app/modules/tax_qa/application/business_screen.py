"""Local screen for questions about the shop's own figures (spec 2026-12-08-store-figures-design §2).

A question is compared, with the embedding model the server already holds, to labelled example sentences: figure
questions (also those the system cannot answer, so the user is told instead of sent to the law) and everything else. It
costs nothing, and a question that passes is still read by a small model, so the limit is wide. The examples are data,
not a keyword list: a figure question of a new kind is added there.
"""

import asyncio
import json
from pathlib import Path

from app.config import Settings
from app.modules.tax_qa.application.conversation_screen import BatchEmbedder, nearest

EXAMPLES = Path(__file__).resolve().parents[3] / "data" / "business_examples.v1.json"


def load_examples(path: Path = EXAMPLES) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("figures") or not data.get("other"):
        raise ValueError("business examples need both labels")
    return data


class BusinessScreen:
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
                                     for label in ("figures", "other")}
        return self._vectors

    async def screen(self, question: str) -> dict:
        examples = await self.vectors()
        vector = await self.embedder.embed_query(question.strip())
        near = {label: nearest(vector, examples[label], self.settings.business_screen_neighbours)
                for label in ("figures", "other")}
        margin = near["figures"] - near["other"]
        return {"figures": (near["figures"] >= self.settings.business_screen_min_similarity
                            and margin >= self.settings.business_screen_min_margin),
                "similarity": round(near["figures"], 4), "margin": round(margin, 4),
                "examples": self.examples.get("version")}
