"""Retrieval Service (spec mục 4.3.3): hybrid vector + full-text search over active, effective chunks,
Reciprocal Rank Fusion, optional cross-encoder rerank, parent (Article) context expansion.
"""

import logging
import re
from dataclasses import dataclass, replace
from datetime import date
from typing import Protocol

from sqlalchemy import ColumnElement, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import tax_codes
from app.config import Settings, get_settings
from app.models.ai_tables import LegalChunk, LegalDocument

log = logging.getLogger(__name__)

WORD = re.compile(r"\w+", re.UNICODE)


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_number: str
    document_title: str
    structure_path: str
    content: str
    token_count: int
    parent_chunk_id: str | None = None
    similarity: float = 0.0
    rerank_score: float | None = None
    score: float = 0.0  # the relevance used by the gate: rerank score if available, else cosine similarity

    def to_state(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "document_number": self.document_number,
            "document_title": self.document_title,
            "structure_path": self.structure_path,
            "content": self.content,
            "token_count": self.token_count,
            "parent_chunk_id": self.parent_chunk_id,
            "score": self.score,
        }


class Reranker(Protocol):
    async def score(self, query: str, texts: list[str]) -> list[float]: ...


class Embedder(Protocol):
    model_name: str

    async def embed_query(self, text: str) -> list[float]: ...


def build_tsquery(keywords: list[str]) -> str | None:
    """OR of keyword phrases for to_tsquery('simple', ...); words inside a phrase are joined with <->."""
    parts: list[str] = []
    for keyword in keywords:
        words = WORD.findall(keyword.lower())
        if words:
            parts.append("(" + " <-> ".join(words) + ")")
    return " | ".join(parts) if parts else None


def build_filters(
    tax_types: list[str] | None,
    on_date: date,
    source_type: str = "legal",
    embedding_model: str | None = None,
) -> list[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = [
        LegalChunk.status == "active",
        LegalChunk.level == "khoan",
        LegalDocument.status == "active",
        LegalDocument.source_type == source_type,
        or_(LegalChunk.effective_from.is_(None), LegalChunk.effective_from <= on_date),
        or_(LegalChunk.effective_to.is_(None), LegalChunk.effective_to > on_date),
        or_(LegalDocument.effective_from.is_(None), LegalDocument.effective_from <= on_date),
        or_(LegalDocument.effective_to.is_(None), LegalDocument.effective_to > on_date),
    ]
    codes = tax_codes.retrieval_codes(tax_types)
    if codes:
        # A tax question also retrieves cross-cutting rules (invoices, tax administration, penalties, OTHER).
        filters.append(LegalChunk.tax_types.overlap(codes))
    if embedding_model:
        # Only chunks embedded by the same model as the query are comparable (and a corpus mid-re-embed stays safe).
        filters.append(LegalChunk.embedding_model == embedding_model)
    return filters


class RetrievalService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None,
        embedder: Embedder | None,
        reranker: Reranker | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.embedder = embedder
        self.reranker = reranker
        self.settings = settings or get_settings()

    @staticmethod
    def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
        scores: dict[str, float] = {}
        for ranking in rankings:
            for rank, item_id in enumerate(ranking, start=1):
                scores[item_id] = scores.get(item_id, 0) + 1 / (k + rank)
        return [item_id for item_id, _ in sorted(scores.items(), key=lambda item: item[1], reverse=True)]

    async def hybrid_search(
        self,
        query: str,
        keywords: list[str],
        tax_types: list[str] | None = None,
        on_date: date | None = None,
        source_type: str = "legal",
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        assert self.session_factory is not None and self.embedder is not None
        top_k = top_k or self.settings.retrieve_top_k
        on_date = on_date or date.today()
        query_vector = await self.embedder.embed_query(query)
        filters = build_filters(tax_types, on_date, source_type, getattr(self.embedder, "model_name", None))
        tsquery = build_tsquery(keywords)

        async with self.session_factory() as session:
            # Filtered HNSW search: keep scanning the graph until enough rows pass the filters (pgvector >= 0.8).
            await session.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
            vector_ids = list(
                await session.scalars(
                    select(LegalChunk.id)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(*filters, LegalChunk.embedding.is_not(None))
                    .order_by(LegalChunk.embedding.cosine_distance(query_vector))
                    .limit(top_k)
                )
            )
            ts = func.to_tsquery("simple", tsquery) if tsquery else func.plainto_tsquery("simple", query)
            text_ids = list(
                await session.scalars(
                    select(LegalChunk.id)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(*filters, LegalChunk.content_tsv.op("@@")(ts))
                    .order_by(func.ts_rank_cd(LegalChunk.content_tsv, ts).desc())
                    .limit(top_k)
                )
            )
            fused = self.reciprocal_rank_fusion([vector_ids, text_ids], k=self.settings.rrf_k)[:top_k]
            if not fused:
                return []
            rows = await session.execute(
                select(
                    LegalChunk,
                    LegalDocument.document_number,
                    LegalDocument.title,
                    (1 - LegalChunk.embedding.cosine_distance(query_vector)).label("similarity"),
                )
                .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                .where(LegalChunk.id.in_(fused))
            )
            by_id = {
                row.LegalChunk.id: RetrievedChunk(
                    chunk_id=row.LegalChunk.id,
                    document_id=row.LegalChunk.document_id,
                    document_number=row.document_number,
                    document_title=row.title,
                    structure_path=row.LegalChunk.structure_path,
                    content=row.LegalChunk.content,
                    token_count=row.LegalChunk.token_count,
                    parent_chunk_id=row.LegalChunk.parent_chunk_id,
                    similarity=float(row.similarity or 0.0),
                    score=float(row.similarity or 0.0),
                )
                for row in rows
            }
        return [by_id[i] for i in fused if i in by_id]

    async def rerank(
        self, query: str, candidates: list[RetrievedChunk], top_k: int | None = None
    ) -> list[RetrievedChunk]:
        top_k = top_k or self.settings.rerank_top_k
        if not candidates:
            return []
        if self.reranker is None:
            return candidates[:top_k]
        try:
            scores = await self.reranker.score(query, [c.content for c in candidates])
        except Exception:
            log.exception("reranker failed; keeping fused order")
            return candidates[:top_k]
        rescored = [replace(c, rerank_score=float(s), score=float(s)) for c, s in zip(candidates, scores, strict=True)]
        return sorted(rescored, key=lambda c: c.score, reverse=True)[:top_k]

    @staticmethod
    def expand_with_parents(
        chunks: list[RetrievedChunk], parents: dict[str, RetrievedChunk], max_tokens: int
    ) -> list[RetrievedChunk]:
        """Swap each child for its parent Article when the budget allows; never exceed max_tokens."""
        result: list[RetrievedChunk] = []
        included: set[str] = set()
        used = 0
        for child in chunks:
            parent = parents.get(child.parent_chunk_id or "")
            if parent is not None and parent.chunk_id in included:
                continue  # the parent article is already in context and contains this child
            if parent is not None and used + parent.token_count <= max_tokens:
                chosen = replace(
                    parent, score=child.score, similarity=child.similarity, rerank_score=child.rerank_score
                )
            elif used + child.token_count <= max_tokens:
                chosen = child
            else:
                break
            result.append(chosen)
            included.add(chosen.chunk_id)
            used += chosen.token_count
        return result

    async def expand_context(self, chunks: list[RetrievedChunk], max_tokens: int | None = None) -> list[RetrievedChunk]:
        assert self.session_factory is not None
        parent_ids = {c.parent_chunk_id for c in chunks if c.parent_chunk_id}
        parents: dict[str, RetrievedChunk] = {}
        if parent_ids:
            async with self.session_factory() as session:
                rows = await session.execute(
                    select(LegalChunk, LegalDocument.document_number, LegalDocument.title)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(LegalChunk.id.in_(parent_ids))
                )
                for row in rows:
                    parents[row.LegalChunk.id] = RetrievedChunk(
                        chunk_id=row.LegalChunk.id,
                        document_id=row.LegalChunk.document_id,
                        document_number=row.document_number,
                        document_title=row.title,
                        structure_path=row.LegalChunk.structure_path,
                        content=row.LegalChunk.content,
                        token_count=row.LegalChunk.token_count,
                    )
        return self.expand_with_parents(chunks, parents, max_tokens or self.settings.max_context_tokens)
