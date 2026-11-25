"""Capture the exact retrieval inputs and contexts used by an evaluation."""

from dataclasses import asdict

from app.shared.errors import IncompleteLegalContext


class CapturingRetrieval:
    def __init__(self, real) -> None:
        self.real, self.record = real, {}

    async def hybrid_search(self, *args, **kwargs):
        rows = await self.real.hybrid_search(*args, **kwargs)
        self.record["raw_candidates"] = [asdict(c) for c in rows]
        return rows

    def capture_ranking(self, rows):
        self.record["candidates"] = [asdict(c) for c in rows]

    async def rerank(self, *args, **kwargs):
        rows = await self.real.rerank(*args, **kwargs)
        self.capture_ranking(rows)
        return rows

    async def expand_context(self, *args, **kwargs):
        try:
            rows = await self.real.expand_context(*args, **kwargs)
        except IncompleteLegalContext:
            self.record["context_incomplete"] = True
            raise
        self.record["expanded"] = [asdict(c) for c in rows]
        return rows

    async def augment_tax_basis(self, chunks, *args, **kwargs):
        augment = getattr(self.real, "augment_tax_basis", None)
        rows = await augment(chunks, *args, **kwargs) if augment else chunks
        self.record["expanded"] = [asdict(c) for c in rows]
        return rows
