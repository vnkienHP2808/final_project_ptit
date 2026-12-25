"""LangSmith datasets (B1) and code evaluators (B3): no network, a fake client stands in for LangSmith."""

from types import SimpleNamespace

from tests.eval.langsmith_datasets import GOLDEN, golden_examples, plan, supermarket_examples, sync
from tests.eval.langsmith_evaluators import (
    GOLDEN_EVALUATORS,
    cites_any_expected,
    cites_expected_doc,
    evaluate_saved,
    refusal_correct,
    trace_cost,
)
from tests.eval.run_eval import load_items


class FakeLangSmith:
    def __init__(self):
        self.datasets: dict[str, dict] = {}
        self.calls: list[str] = []

    def has_dataset(self, *, dataset_name):
        return dataset_name in self.datasets

    def create_dataset(self, name, *, description=None):
        self.calls.append("create_dataset")
        self.datasets[name] = {}
        return SimpleNamespace(id=name)

    def read_dataset(self, *, dataset_name):
        return SimpleNamespace(id=dataset_name)

    def list_examples(self, *, dataset_name):
        return list(self.datasets[dataset_name].values())

    def _store(self, dataset_id, rows):
        for row in rows:
            meta = {**row["metadata"], **({"dataset_split": [row["split"]]} if "split" in row else {})}
            self.datasets[dataset_id][row["id"]] = SimpleNamespace(id=row["id"], inputs=row["inputs"],
                                                                   outputs=row["outputs"], metadata=meta)

    def create_examples(self, *, dataset_id, examples):
        self.calls.append(f"create {len(examples)}")
        self._store(dataset_id, examples)

    def update_examples(self, *, dataset_id, updates):
        self.calls.append(f"update {len(updates)}")
        self._store(dataset_id, updates)

    def delete_examples(self, ids):
        self.calls.append(f"delete {len(ids)}")
        for rows in self.datasets.values():
            for i in ids:
                rows.pop(i, None)


def test_examples_cover_both_sets_with_stable_ids_and_the_golden_split():
    golden, market = golden_examples(), supermarket_examples()
    assert (len(golden), len(market)) == (50, 47)
    assert [e.id for e in golden] == [e.id for e in golden_examples()]
    assert len({e.id for e in golden + market}) == 97
    assert {e.split for e in golden} == {"dev", "test"}
    assert all(e.outputs["check"] for e in market)
    by_row = {e.metadata["row_id"]: e for e in golden}
    assert by_row["gqa_018"].outputs["expected_doc"] == "108/2025/QH15"
    assert set(by_row["gqa_018"].inputs) == {"question", "as_of_date"}


def test_a_second_sync_sends_nothing_and_a_changed_row_is_updated_not_duplicated():
    client, golden = FakeLangSmith(), golden_examples()
    dry = sync(client, "smallbiz-golden-qa", golden, push=False, prune=False)
    assert (len(dry.create), client.calls) == (50, [])
    sync(client, "smallbiz-golden-qa", golden, push=True, prune=False)
    assert client.calls == ["create_dataset", "create 50"]
    again = sync(client, "smallbiz-golden-qa", golden, push=True, prune=False)
    assert (again.same, again.create, again.update, client.calls[2:]) == (50, [], [], [])
    changed = [golden[0].__class__(**{**vars(golden[0]), "outputs": {**golden[0].outputs, "expected_path": "Điều 1"}}),
               *golden[1:-1]]
    todo = sync(client, "smallbiz-golden-qa", changed, push=True, prune=True)
    assert ([e.id for e in todo.update], todo.extra) == ([golden[0].id], [golden[-1].id])
    assert client.calls[2:] == ["update 1", "delete 1"] and len(client.datasets["smallbiz-golden-qa"]) == 49


def test_plan_sees_a_changed_split_as_an_update():
    example = golden_examples()[0]
    held = SimpleNamespace(id=example.id, inputs=example.inputs, outputs=example.outputs,
                           metadata={**example.metadata, "dataset_split": ["other"]})
    assert plan([example], [held]).update == [example]


REF = {"expected_doc": "108/2025/QH15", "expected_path": "Điều 15", "secondary_docs": ["89/2026/TT-BTC"],
       "secondary_paths": ["Điều 21 > Khoản 3"], "must_refuse": False, "needs_clarification": False}


def reply(*citations, **extra):
    return {"citations": [{"document_number": d, "structure_path": p} for d, p in citations], "confidence": 0.8,
            "intent": "tax_question", **extra}


def test_citation_evaluators_follow_run_eval_and_skip_rows_to_refuse():
    assert cites_expected_doc(reply(("108/2025/QH15", "Điều 15 > Khoản 1–2")), REF)["score"] == 1
    assert cites_expected_doc(reply(("89/2026/TT-BTC", "Điều 21 > Khoản 3")), REF)["score"] == 0
    assert cites_any_expected(reply(("89/2026/TT-BTC", "Điều 21 > Khoản 3")), REF)["score"] == 1
    assert cites_any_expected(reply(("89/2026/TT-BTC", "Điều 22")), REF)["score"] == 0
    refuse = {**REF, "must_refuse": True}
    assert cites_expected_doc(reply(), refuse)["score"] is None and cites_any_expected(reply(), refuse)["score"] is None


def test_refusal_is_scored_both_ways_and_a_clarification_row_expects_one():
    declined = reply(intent="out_of_scope")
    asked_back = reply(confidence=0.1, clarification="Anh/chị cho biết kỳ tính thuế?")
    assert refusal_correct(declined, {**REF, "must_refuse": True})["score"] == 1
    assert refusal_correct(asked_back, {**REF, "needs_clarification": True})["score"] == 1
    assert refusal_correct(declined, REF)["score"] == 0
    assert refusal_correct(reply(("108/2025/QH15", "Điều 15")), REF)["score"] == 1


def test_trace_cost_sums_ai_traces_rows_and_says_why_it_has_none():
    rows = {"t1": [(0.0012, 1500), (0.0003, 700)]}
    evaluator = trace_cost(lambda trace_id: rows.get(trace_id, []))
    scores = {r["key"]: r["score"] for r in evaluator({"trace_id": "t1"})["results"]}
    assert scores == {"cost_usd": 0.0015, "llm_ms": 2200, "llm_calls": 2}
    missing = evaluator({"trace_id": "t9"})["results"]
    assert {r["score"] for r in missing} == {None} and "ai_traces" in missing[0]["comment"]
    assert "trace_id" in evaluator({})["results"][0]["comment"]


def test_langsmith_accepts_every_evaluator_signature():
    from langsmith.evaluation.evaluator import _normalize_evaluator_func

    for evaluator in [*GOLDEN_EVALUATORS, trace_cost(lambda _: [])]:
        _normalize_evaluator_func(evaluator)


def test_offline_scores_agree_with_run_eval_score_on_the_same_replies():
    from tests.eval.run_eval import score

    golden = golden_examples()
    items = load_items(GOLDEN)
    answers = {i.id: (reply((i.expected_document, i.expected_path or "")) if n % 2 else reply())
               for n, i in enumerate(items)}
    scored = evaluate_saved(answers, golden)
    answerable = [i for i in items if not i.must_refuse]
    ours = sum(scored[i.id]["cites_expected"] for i in answerable) / len(answerable)
    assert round(ours, 4) == score(items, answers)["citation_accuracy"]
