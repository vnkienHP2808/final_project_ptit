"""Hybrid fusion preserves bounded lexical lanes without changing cosine relevance."""

from app.modules.tax_qa.domain.retrieval import fuse_rankings, reserve_keyword_coverage
from tests.unit.test_retrieval import chunk


def test_rare_keyword_match_survives_dense_overlap_but_cannot_take_whole_pool():
    primary = [chunk(str(i)) for i in range(20)]
    primary[-1].lexical_priority = True
    alternate = list(reversed(primary[:-1]))
    result = fuse_rankings(primary, alternate, 10)
    assert len(result) == 10 and "19" in {c.chunk_id for c in result}
    assert result[0].score == primary[-1].score == result[0].similarity


def test_keyword_floor_cannot_create_ids_or_duplicates_and_is_bounded():
    result = reserve_keyword_coverage([str(i) for i in range(20)], ["missing", "19", "19", "18", "17", "16"], 4)
    assert result == ["19", "18", "0", "1"]


def test_no_keywords_retains_original_fusion():
    assert reserve_keyword_coverage(["a", "b", "c"], [], 2) == ["a", "b"]


async def test_default_reranker_can_consider_a_clause_beyond_the_old_top_ten():
    from app.config import Settings
    from app.modules.tax_qa.retrieval import RetrievalService

    class Ranker:
        async def score(self, query, texts):
            return [1.0 if "nội dung 12" == text else 0.1 for text in texts]

    service = RetrievalService(None, None, Ranker(), Settings(_env_file=None))
    ranked = await service.rerank("synthetic", [chunk(str(i)) for i in range(20)])
    assert ranked[0].chunk_id == "12" and ranked[0].score == 0.5
