"""Rebuilding the agent's context from saved traces (0 USD, no DB)."""

import json
from datetime import date
from types import SimpleNamespace

from tests.eval.agent_contexts import ContextRef, context_refs, pick_version


def ctx_event(label, chunk_id, doc="69/2025/TT-BTC", path="Điều 9", role="retrieved"):
    payload = {"label": label, "chunk_id": chunk_id, "document_number": doc, "structure_path": path, "role": role,
               "sha256": "x"}
    return {"node": "retrieval_context_chunk", "output_excerpt": json.dumps(payload, ensure_ascii=False)}


def research_event(added, context):
    payload = {"turns": 2, "context": context, "searches": [{"round": 1, "added": added}]}
    return {"node": "agent_research", "output_excerpt": json.dumps(payload, ensure_ascii=False)}


def turn(traces, citations=()):
    return {"response": {"citations": list(citations)}, "traces": traces}


def test_context_ids_of_the_summary_settle_the_context():
    named = [["C1", "1/2031/ND", "Điều 1", "id1"], ["C2", "1/2031/ND", "Điều 2", "id2"]]
    summary = {"turns": 1, "context": 2, "context_ids": named, "searches": []}
    event = {"node": "agent_research", "output_excerpt": json.dumps(summary, ensure_ascii=False)}
    refs, complete = context_refs(turn([ctx_event("C1", "id1"), event]))
    assert complete and [(r.label, r.chunk_id) for r in refs] == [("C1", "id1"), ("C2", "id2")]


def test_context_refs_initial_then_agent_added_in_label_order():
    t = turn([ctx_event("C1", "id1"), ctx_event("C2", "id2"),
              # a truncated excerpt of the model's own output
              {"node": "agent_research", "output_excerpt": '{"tool_calls": [{"id": "call_1", "na'},
              research_event(["C3 174/2025/NĐ-CP | Điều 1"], context=3)],
             citations=[{"label": "C3", "chunk_id": "id3"}])
    refs, complete = context_refs(t)
    assert complete
    assert [r.label for r in refs] == ["C1", "C2", "C3"]
    assert refs[2] == ContextRef("C3", "174/2025/NĐ-CP", "Điều 1", "id3", "agent")  # chunk id taken from the citation


def test_context_refs_incomplete_when_count_differs_from_trace():
    refs, complete = context_refs(turn([ctx_event("C1", "id1"), research_event([], context=2)]))
    assert [r.label for r in refs] == ["C1"]
    assert not complete


def test_context_refs_incomplete_when_label_reused_for_another_chunk():
    refs, complete = context_refs(turn([ctx_event("C1", "id1"), ctx_event("C1", "id9")]))
    assert not complete


def test_context_refs_incomplete_when_cited_label_missing():
    refs, complete = context_refs(turn([ctx_event("C1", "id1")], citations=[{"label": "C4", "chunk_id": "id4"}]))
    assert not complete


def test_context_refs_without_agent_research_uses_retrieval_only():
    refs, complete = context_refs(turn([ctx_event("C1", "id1"), ctx_event("C2", "id2")]))
    assert complete and [r.chunk_id for r in refs] == ["id1", "id2"]


def row(status="active", start=None, end=None, content="x"):
    return SimpleNamespace(status=status, effective_from=start, effective_to=end, content=content)


def test_pick_version_prefers_the_one_in_force():
    old = row(start=date(2020, 1, 1), end=date(2025, 6, 30), content="cũ")
    new = row(start=date(2025, 7, 1), content="mới")
    assert pick_version([old, new], date(2026, 10, 16)).content == "mới"


def test_pick_version_ambiguous_returns_none():
    assert pick_version([row(content="a"), row(content="b")], date(2026, 10, 16)) is None


def test_pick_version_single_row_even_if_not_in_force():
    only = row(start=date(2027, 1, 1), content="sau")
    assert pick_version([only], date(2026, 10, 16)).content == "sau"


def test_pick_version_on_the_day_the_new_text_starts_takes_the_new_one():
    old = row(start=date(2020, 12, 5), end=date(2026, 1, 16), content="cũ")
    new = row(start=date(2026, 1, 16), content="mới")
    assert pick_version([old, new], date(2026, 1, 16)).content == "mới"
    assert pick_version([old, new], date(2026, 1, 15)).content == "cũ"
