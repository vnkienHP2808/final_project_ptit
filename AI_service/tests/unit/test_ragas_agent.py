"""Classification and summary of the agent RAGAS run (no provider requests, no DB)."""

from tests.eval.ragas_agent import classify, summarize


def saved(status="answered", citations=({"label": "C1"},), complete=True):
    return {"complete": complete,
            "turns": [{"response": {"status": status, "citations": list(citations), "answer": "x [C1]."}}]}


def test_classify_scorable():
    assert classify(saved()) == "scorable"


def test_classify_not_answered_statuses_and_no_citation():
    for status in ("needs_clarification", "insufficient_evidence", "out_of_scope", "error"):
        assert classify(saved(status=status)) == "not_answered"
    assert classify(saved(citations=())) == "not_answered"


def test_classify_infra_error():
    assert classify(None) == "infra_error"
    assert classify(saved(complete=False)) == "infra_error"
    assert classify({"complete": True, "turns": []}) == "infra_error"


def judged(qid, category, split, faith, rel, prec, rec, web=False):
    return {"question_id": qid, "category": category, "split": split, "faithfulness": faith,
            "answer_relevancy": rel, "context_precision": prec, "context_recall": rec,
            "context_incomplete": prec is None, "with_web_sources": web, "cost_usd": 0.1}


def test_summarize_overall_and_by_category():
    rows = [judged("q1", "single_clause", "dev", 1.0, 0.8, 1.0, 1.0),
            judged("q2", "multi_hop", "test", 0.5, 0.6, None, None, web=True)]
    statuses = [{"question_id": "q1", "category": "single_clause", "status": "answered", "kind": "scorable"},
                {"question_id": "q3", "category": "out_of_scope_easy", "status": "out_of_scope",
                 "kind": "not_answered"}]
    report = summarize(rows, statuses)
    assert report["all"]["n_judged"] == 2
    assert report["all"]["context_incomplete"] == 1
    assert report["all"]["context_precision"]["n"] == 1
    assert report["by_category"]["multi_hop"]["faithfulness"]["mean"] == 0.5
    assert report["statuses"]["out_of_scope_easy"] == {"out_of_scope": 1}


def test_summarize_metric_without_values_has_no_mean():
    report = summarize([judged("q1", "single_clause", "dev", 1.0, 0.8, None, None)], [])
    assert report["all"]["context_recall"] == {"n": 0, "mean": None, "ci95": None}


def test_summarize_counts_web():
    report = summarize([judged("q1", "single_clause", "dev", 1.0, 0.8, 1.0, 1.0, web=True)], [])
    assert report["all"]["with_web_sources"] == 1


def test_dated_judge_reuses_the_context_scores_and_marks_its_version(monkeypatch):
    import asyncio

    from tests.eval import ragas_agent

    async def fake_dated(gateway, embedder, outcome, question, as_of):
        assert as_of.isoformat() == "2026-10-16"
        return {"faithfulness": 1.0, "answer_relevancy": 0.7, "cost_usd": 0.01, "judge_version": "dated-v1"}

    async def no_context(*args, **kwargs):
        raise AssertionError("context must be reused, not judged again")

    monkeypatch.setattr(ragas_agent, "judge_one_dated", fake_dated)
    monkeypatch.setattr(ragas_agent, "judge_context", no_context)
    row = {"id": "g2_001", "query": "q", "as_of_date": "2026-10-16", "category": "temporal", "split": "dev"}
    known = {"context_precision": 0.8, "context_recall": 0.9, "n_context": 5, "context_incomplete": False}
    result = asyncio.run(ragas_agent.judge_turn(None, None, row, {"answer": "a", "citations": []}, {}, dated=True,
                                                known_context=known))
    assert result["judge_version"] == "dated-v1" and result["context_reused"]
    assert (result["context_precision"], result["context_recall"], result["cost_usd"]) == (0.8, 0.9, 0.01)
