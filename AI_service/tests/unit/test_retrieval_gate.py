"""Retrieval regression gate: scoring, verdict, report and the LangSmith experiment, on made-up data (no DB, no
network; the gate's own run needs the local frozen inputs and the database)."""

from datetime import date
from types import SimpleNamespace

import tests.eval.retrieval_gate as gate
from tests.eval.langsmith_datasets import example_id


def chunk(cid, parent=None, doc="1/2026/TT-BTC", path="Điều 1"):
    return SimpleNamespace(chunk_id=cid, parent_chunk_id=parent, document_number=doc, structure_path=path)


META = {"g1": {"parent": "p1", "status": "active", "effective_from": date(2026, 1, 1), "effective_to": None},
        "old": {"parent": None, "status": "active", "effective_from": None, "effective_to": date(2026, 7, 1)}}


def test_a_gold_chunk_its_parent_or_child_counts_and_only_within_30_and_in_force():
    case = {"set": "golden", "on_date": "2026-10-16", "gold_chunk_ids": ["g1", "old"]}
    assert gate.score(case, [[chunk("x"), chunk("g1")]], META) == {"set": "golden", "hit": True, "rank": 2}
    assert gate.score(case, [[chunk("x")], [chunk("c", parent="g1")]], META)["rank"] == 1  # a child of the gold
    assert gate.score(case, [[chunk("p1")]], META)["hit"]  # the gold's parent
    assert not gate.score(case, [[chunk("x")] * 30 + [chunk("g1")]], META)["hit"]  # 31st: not handed to ranking
    assert gate.score({**case, "gold_chunk_ids": ["old"]}, [[chunk("old")]], META) is None  # repealed that day


def test_a_supermarket_target_matches_its_article_or_a_part_of_it():
    case = {"set": "market", "targets": [["1/2026/TT-BTC", "Điều 3"], ["2/2026/NĐ-CP", "Điều 9"]]}
    pools = [[chunk("a", path="Điều 2"), chunk("b", path="Điều 3 > Khoản 1")]]
    assert gate.score(case, pools, META) == {"set": "market", "hit": True,
                                             "targets": {"1/2026/TT-BTC Điều 3": 2, "2/2026/NĐ-CP Điều 9": None}}


def results(**rows):
    out = {}
    for qid, value in rows.items():
        name = {"h": "holdout", "g": "golden", "m": "market"}[qid[0]]
        out[qid] = ({"set": name, "hit": any(v is not None for v in value.values()), "targets": value}
                    if name == "market" else {"set": name, "hit": value is not None, "rank": value})
    return out


BASE = results(h1=3, h2=None, g1=1, g2=5, m1={"A": 4, "B": 7, "C": 10, "D": 2})


def test_the_same_result_passes_and_a_lost_question_fails_even_when_another_is_gained():
    assert gate.compare(BASE, BASE)["passed"]
    traded = results(h1=None, h2=8, g1=1, g2=5, m1={"A": 4, "B": 7, "C": 10, "D": 2})
    assert gate.compare(BASE, traded)["passed"]  # one lost, one gained: same count
    lost = results(h1=None, h2=None, g1=1, g2=9, m1={"A": 4, "B": 7, "C": 10, "D": 2})
    verdict = gate.compare(BASE, lost)
    assert not verdict["passed"] and verdict["lost"] == ["h1"] and verdict["rank_worse"] == ["g2"]
    assert verdict["failures"] == ["holdout: 0/2 < mốc 1/2"]


def test_target_passages_may_drop_within_the_tolerance_only():
    two = results(h1=3, h2=None, g1=1, g2=5, m1={"A": 4, "B": None, "C": None, "D": 2})
    assert gate.compare(BASE, two, target_tolerance=2)["passed"]
    verdict = gate.compare(BASE, two, target_tolerance=1)
    assert verdict["failures"] == ["đoạn đích siêu thị: 2 < mốc 4 − 1"]


def test_a_question_on_one_side_only_is_listed_not_counted_and_the_report_says_why():
    verdict = gate.compare(BASE, {k: v for k, v in BASE.items() if k != "g2"})
    assert verdict["only_baseline"] == ["g2"] and not verdict["passed"]  # golden 1/1 < 2/2: a hit went missing
    text = gate.render(verdict)
    assert "golden" in text and "KHÔNG ĐẠT" in text and "Chỉ có ở mốc: g2" in text
    assert gate.render(gate.compare(BASE, BASE)).endswith("=> ĐẠT")


class FakeLangSmith:
    def __init__(self):
        self.projects, self.runs, self.feedback = {}, [], []

    def read_dataset(self, *, dataset_name):
        return SimpleNamespace(id=dataset_name)

    def create_project(self, name, **kwargs):
        self.projects[name] = kwargs

    def create_run(self, name, inputs, run_type, **kwargs):
        self.runs.append({"inputs": inputs, **kwargs})

    def create_feedback(self, run_id, key, **kwargs):
        self.feedback.append((key, kwargs["score"]))

    def flush(self):
        pass


def test_only_the_golden_rows_go_to_langsmith_on_the_golden_dataset():
    client = FakeLangSmith()
    cases = {q: {"question": f"Câu {q}?"} for q in BASE}
    current = {q: {**r, "ms": 120} for q, r in BASE.items()}
    assert gate.push_golden(client, current, cases, "retrieval-gate-x") == 2
    assert client.projects["retrieval-gate-x"]["reference_dataset_id"] == "smallbiz-golden-qa"
    assert [r["inputs"]["question"] for r in client.runs] == ["Câu g1?", "Câu g2?"]
    wanted = [example_id("smallbiz-golden-qa", q) for q in ("g1", "g2")]
    assert [r["reference_example_id"] for r in client.runs] == wanted
    assert (client.runs[0]["end_time"] - client.runs[0]["start_time"]).total_seconds() == 0.12
    assert client.feedback == [("gold_in_30", 1), ("gold_rank", 1), ("gold_in_30", 1), ("gold_rank", 5)]
