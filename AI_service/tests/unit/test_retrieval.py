from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.models.ai_tables import LegalChunk, LegalDocument
from app.services.retrieval import RetrievalService, RetrievedChunk, build_filters, build_tsquery


def chunk(chunk_id: str, score: float = 0.5, tokens: int = 100, parent: str | None = None) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        document_id="d1",
        document_number="99/2099/TT-TEST",
        document_title="Thông tư mẫu",
        structure_path=f"Điều {chunk_id}",
        content=f"nội dung {chunk_id}",
        token_count=tokens,
        parent_chunk_id=parent,
        similarity=score,
        score=score,
    )


def test_reciprocal_rank_fusion_rewards_items_present_in_both_rankings() -> None:
    result = RetrievalService.reciprocal_rank_fusion([["a", "b"], ["b", "c"]])
    assert result[0] == "b"


def test_build_tsquery_joins_keywords_with_or_and_phrases_with_follow_by() -> None:
    assert build_tsquery(["thuế suất", "xuất khẩu"]) == "(thuế <-> suất) | (xuất <-> khẩu)"


def test_build_tsquery_strips_operators_and_empty_keywords() -> None:
    assert build_tsquery(["VAT!", "  ", "0%", "a & b"]) == "(vat) | (0) | (a <-> b)"
    assert build_tsquery([]) is None


def test_filters_restrict_to_active_effective_children_and_tax_types() -> None:
    stmt = select(LegalChunk.id).join(LegalDocument).where(*build_filters(["VAT"], date(2026, 9, 23), "legal"))
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    assert "legal_chunks.status = " in sql
    assert "legal_chunks.level = " in sql
    assert "legal_documents.status = " in sql
    assert "legal_documents.effective_from IS NULL OR legal_documents.effective_from <=" in sql
    assert "legal_documents.effective_to IS NULL OR legal_documents.effective_to >" in sql
    assert "legal_chunks.tax_types && " in sql
    assert "legal_documents.source_type = " in sql


def test_filters_restrict_to_the_active_embedding_model() -> None:
    stmt = (
        select(LegalChunk.id)
        .join(LegalDocument)
        .where(*build_filters(None, date(2026, 1, 1), "legal", embedding_model="BAAI/bge-m3"))
    )
    assert "legal_chunks.embedding_model = " in str(stmt.compile(dialect=postgresql.dialect()))


def test_filters_without_tax_types_do_not_filter_on_tax_types() -> None:
    stmt = select(LegalChunk.id).join(LegalDocument).where(*build_filters(None, date(2026, 1, 1), "legal"))
    assert "tax_types" not in str(stmt.compile(dialect=postgresql.dialect()))


class FakeReranker:
    def __init__(self, scores: dict[str, float]) -> None:
        self.scores = scores

    async def score(self, query: str, texts: list[str]) -> list[float]:
        return [self.scores[t.split()[-1]] for t in texts]


async def test_rerank_orders_by_reranker_score_and_truncates() -> None:
    service = RetrievalService(
        session_factory=None, embedder=None, reranker=FakeReranker({"a": 0.1, "b": 0.9, "c": 0.5})
    )
    ranked = await service.rerank("q", [chunk("a"), chunk("b"), chunk("c")], top_k=2)
    assert [c.chunk_id for c in ranked] == ["b", "c"]
    assert ranked[0].score == 0.9 and ranked[0].rerank_score == 0.9


async def test_rerank_without_reranker_keeps_order_and_similarity_score() -> None:
    service = RetrievalService(session_factory=None, embedder=None, reranker=None)
    ranked = await service.rerank("q", [chunk("a", 0.7), chunk("b", 0.4), chunk("c", 0.2)], top_k=2)
    assert [c.chunk_id for c in ranked] == ["a", "b"]
    assert ranked[0].score == 0.7


async def test_rerank_falls_back_when_reranker_raises() -> None:
    class Broken:
        async def score(self, query, texts):
            raise RuntimeError("model missing")

    service = RetrievalService(session_factory=None, embedder=None, reranker=Broken())
    ranked = await service.rerank("q", [chunk("a", 0.3), chunk("b", 0.6)], top_k=5)
    assert [c.chunk_id for c in ranked] == ["a", "b"]


def test_expand_context_replaces_children_with_parents_within_budget() -> None:
    children = [
        chunk("c1", tokens=100, parent="p1"),
        chunk("c2", tokens=100, parent="p1"),
        chunk("c3", tokens=100, parent="p2"),
    ]
    parents = {
        "p1": chunk("p1", tokens=300),
        "p2": chunk("p2", tokens=5000),  # too big for the remaining budget -> keep the child
    }
    expanded = RetrievalService.expand_with_parents(children, parents, max_tokens=1000)
    assert [c.chunk_id for c in expanded] == ["p1", "c3"]
    assert expanded[0].score == children[0].score  # parent inherits the child's relevance


def test_expand_context_stops_at_token_budget() -> None:
    children = [chunk("a", tokens=600), chunk("b", tokens=600)]
    expanded = RetrievalService.expand_with_parents(children, {}, max_tokens=1000)
    assert [c.chunk_id for c in expanded] == ["a"]
