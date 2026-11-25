"""A JEV ranking that fails falls back to the local ranking instead of failing the turn (13/11 retail_044)."""

from dataclasses import replace

from app.config import Settings
from app.modules.tax_qa.domain.retrieval import RetrievedChunk
from app.modules.tax_qa.workflows.nodes.jev import JevRetrieval
from app.modules.tax_qa.workflows.nodes.retrieval import relevance_gate
from app.shared.errors import JevUnavailableError
from app.shared.tracing import TraceContext


def chunk(i: int, cosine: float) -> RetrievedChunk:
    return RetrievedChunk(chunk_id=f"c{i}", document_id="d", document_number="n", document_title="t",
                          structure_path="Điều 1", content="x", token_count=1, score=cosine)


class TimedOutGuard:
    async def jev_rerank_chunks(self, *args, **kwargs):
        raise JevUnavailableError("JEV request failed (TimeoutError)")


class LocalRanking:
    def __init__(self) -> None:
        self.calls: list[int | None] = []

    async def rerank(self, query, candidates, top_k=None, **kwargs):
        self.calls.append(top_k)
        return candidates[:top_k]


async def test_a_failed_jev_ranking_falls_back_to_the_local_ranking():
    trace, local = TraceContext(), LocalRanking()
    settings = Settings(_env_file=None, enable_jev=True)
    ranked = await JevRetrieval(local, TimedOutGuard(), settings, trace).rerank(
        "q", [chunk(1, 0.8), chunk(2, 0.6)], top_k=1)
    assert [c.chunk_id for c in ranked] == ["c1"]
    assert all(c.jev_fallback for c in ranked)
    assert local.calls == [1]
    assert [e.node_name for e in trace.events] == ["jev_rerank_fallback"]


class SlowReranker:
    def __init__(self) -> None:
        self.called = False

    async def score(self, query, texts):
        self.called = True
        return [1.0] * len(texts)


async def test_without_local_fallback_a_failed_jev_ranking_keeps_the_fused_order_at_once():
    from app.modules.tax_qa.retrieval import RetrievalService

    reranker = SlowReranker()
    settings = Settings(_env_file=None, enable_jev=True, jev_fallback_local_rerank=False)
    service = RetrievalService(None, None, reranker, settings)
    ranked = await JevRetrieval(service, TimedOutGuard(), settings, None).rerank(
        "q", [chunk(1, 0.8), chunk(2, 0.6)], top_k=1)
    assert [c.chunk_id for c in ranked] == ["c1"] and all(c.jev_fallback for c in ranked)
    assert not reranker.called
    # the default keeps today's behaviour: the local ranking runs
    on = Settings(_env_file=None, enable_jev=True)
    await JevRetrieval(RetrievalService(None, None, reranker, on), TimedOutGuard(), on, None).rerank(
        "q", [chunk(1, 0.8)], top_k=1)
    assert reranker.called


def test_the_gate_reads_the_scale_that_ranked_the_passages():
    jev_on, jev_off = Settings(_env_file=None, enable_jev=True), Settings(_env_file=None)
    ranked_by_jev = [replace(chunk(1, 0.8), rerank_score=2.0)]
    fallback = [replace(chunk(1, 0.8), jev_fallback=True)]
    assert relevance_gate(ranked_by_jev, jev_on) == ("jev", jev_on.jev_rerank_min_score)
    # JEV's 0..3 threshold would reject every locally ranked passage; the local ranking keeps the cosine gate
    assert relevance_gate(fallback, jev_on) == ("cosine", jev_on.relevance_threshold)
    assert relevance_gate(ranked_by_jev, jev_off) == ("cosine", jev_off.relevance_threshold)


async def test_the_log_names_the_order_actually_used(caplog):
    # 22/11: "local ranking used instead" was logged with JEV_FALLBACK_LOCAL_RERANK=false, when the fused order was kept
    import logging
    for local, said in ((True, "local ranking used instead"), (False, "fused search order kept")):
        caplog.clear()
        settings = Settings(_env_file=None, enable_jev=True, jev_fallback_local_rerank=local)
        with caplog.at_level(logging.WARNING, logger="app.modules.tax_qa.workflows.nodes.jev"):
            await JevRetrieval(LocalRanking(), TimedOutGuard(), settings, None).rerank("q", [chunk(1, 0.8)], top_k=1)
        assert said in caplog.text and len(caplog.records) == 1
