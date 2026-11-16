"""Retrieved passages and pure ranking/context-budget rules."""

import math
from dataclasses import dataclass, field, replace
from typing import Literal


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
    score: float = 0.0  # cosine for baseline relevance; JEV uses its separate rerank_score (0..3)
    context_role: str = "retrieved"
    amends_document_number: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    lexical_priority: bool = False  # bounded keyword coverage, not a replacement for cosine relevance
    document_type: str | None = None
    tax_types: list[str] = field(default_factory=list)
    reference_documents: list[str] = field(default_factory=list)
    reading_copy_of: str | None = None  # reviewed unchanged article; actual citation identity is retained
    unit_ids: list[str] = field(default_factory=list)
    branch_ids: list[str] = field(default_factory=list)  # planned cases this passage was searched for
    jev_fallback: bool = False  # ranked locally because the JEV ranking failed: gate on cosine, not JEV's 0..3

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
            "context_role": self.context_role,
            "amends_document_number": self.amends_document_number,
            "effective_from": self.effective_from,
            "effective_to": self.effective_to,
            "document_type": self.document_type,
            "tax_types": self.tax_types,
            "reference_documents": self.reference_documents,
            "reading_copy_of": self.reading_copy_of,
            "unit_ids": self.unit_ids,
            # Only when planned: the JEV judge payload is identical to before with the flag off.
            **({"branch_ids": self.branch_ids} if self.branch_ids else {}),
        }


def relevance_decision(chunks: list[RetrievedChunk], *, method: Literal["cosine", "jev"], threshold: float) -> dict:
    """Apply the threshold on the scale that produced the selected ranking.

    Local cross-encoder scores only order baseline results; their calibrated
    relevance gate still uses cosine. JEV explicitly grades passage relevance
    on 0..3 and must not be vetoed by that unrelated cosine threshold.
    """
    upper = 3 if method == "jev" else 1
    lower = 0 if method == "jev" else -1
    scores = [c.rerank_score if method == "jev" else c.score for c in chunks]
    valid = [
        float(s)
        for s in scores
        if not isinstance(s, bool) and isinstance(s, (int, float)) and math.isfinite(s) and lower <= s <= upper
    ]
    best = max(valid, default=None)
    return {
        "method": method,
        "threshold": threshold,
        "best_score": best,
        "candidate_count": len(chunks),
        "valid_score_count": len(valid),
        "passed": best is not None and best >= threshold,
    }


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item_id in enumerate(ranking, start=1):
            scores[item_id] = scores.get(item_id, 0) + 1 / (k + rank)
    return [item_id for item_id, _ in sorted(scores.items(), key=lambda item: item[1], reverse=True)]


def fuse_rankings(
    primary: list[RetrievedChunk], alt: list[RetrievedChunk], top_k: int, rrf_k: int = 60
) -> list[RetrievedChunk]:
    """Reciprocal Rank Fusion of two rankings of chunks; a chunk found by both rises, ties keep primary order."""
    return fuse_searches([primary, alt], top_k, rrf_k)


def fuse_searches(rankings: list[list[RetrievedChunk]], top_k: int, rrf_k: int = 60) -> list[RetrievedChunk]:
    """Fuse requested facets in one bounded pool; primary metadata wins duplicate IDs."""
    if not rankings:
        return []
    by_id = {c.chunk_id: c for rows in reversed(rankings) for c in rows}
    fused = reciprocal_rank_fusion([[c.chunk_id for c in rows] for rows in rankings], k=rrf_k)
    protected = [c.chunk_id for c in rankings[0] if c.lexical_priority]
    return [by_id[i] for i in reserve_keyword_coverage(fused, protected, top_k)]


def reserve_keyword_coverage(fused: list[str], keyword_hits: list[str], top_k: int) -> list[str]:
    """Keep at most half the pool for explicit keyword hits; the rest retains hybrid ranking.

    In particular, a match to a rare legal action must not disappear when many dense results also
    match a common phrase. No chunk is added unless a search actually returned it.
    """
    available = set(fused)
    protected = list(dict.fromkeys(cid for cid in keyword_hits if cid in available))[: max(1, top_k // 2)]
    return list(dict.fromkeys([*protected, *fused]))[:top_k]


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
                parent,
                score=child.score,
                similarity=child.similarity,
                rerank_score=child.rerank_score,
                reference_documents=sorted(set(parent.reference_documents + child.reference_documents)),
            )
        elif used + child.token_count <= max_tokens:
            chosen = child
        else:
            break
        result.append(chosen)
        included.add(chosen.chunk_id)
        used += chosen.token_count
    return result
