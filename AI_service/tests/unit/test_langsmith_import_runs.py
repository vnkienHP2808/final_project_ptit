"""Saved runs to LangSmith experiments (B2): grade parsing, run building and upload, with a fake client.
The check against the real saved runs is skipped where docs/verification (git-ignored) is absent."""

import json
from types import SimpleNamespace

import pytest

import tests.eval.langsmith_import_runs as imp


def write_run(path, question, *, answer="Trả lời", latency=12.5, transport_error=None, status="answered"):
    turn = {"request": {"question": question}, "latency_s": latency}
    if transport_error:
        turn |= {"transport_error": transport_error, "error": ""}
    else:
        turn["response"] = {"answer": answer, "status": status, "citations": [
            {"document_number": "254/2026/NĐ-CP", "structure_path": "Điều 7", "quote": "…"}], "trace_id": "t1",
            "error_code": "jev_unavailable" if status == "error" else None}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"started_at_utc": "2026-11-22T10:34:04+00:00", "trace_cost_recorded_usd": 0.0108,
                                "runtime_prompts": {"answer": "v19"}, "turns": [turn]}), encoding="utf-8")


@pytest.fixture
def verify(tmp_path, monkeypatch):
    monkeypatch.setattr(imp, "VERIFY", tmp_path)
    table = tmp_path / "FULL50_V4_V5_20261122/grades_001_025.md"
    table.parent.mkdir(parents=True)
    table.write_text("\n".join([
        "| Câu | v5 | v4 | Lý do ngắn |", "|---|---|---|---|",
        "| 001 | đạt | sai | v4 thiếu nhánh. |",
        "| 002 | sai (lỗi `ReadError`) | đạt | Không có câu trả lời. |",
        "| 003 | sai | — | v5 suy từ dữ kiện chưa đủ. |",
        "| 043–050 | — | — | Chưa đo. |"]), encoding="utf-8")
    for qid, kwargs in (("001", {}), ("002", {"transport_error": "ReadError"}), ("003", {})):
        write_run(tmp_path / f"AGENT_TOOLS_20261118/full50_v5/retail_{qid}_a.json", f"Câu {qid}?", **kwargs)
    return tmp_path


def test_grade_tables_read_pass_fail_errors_and_skip_unrun_rows(verify):
    v5, v4 = imp.grades("v5"), imp.grades("v4")
    assert v5 == {"001": (1, "v4 thiếu nhánh."), "002": (0, "sai (lỗi `ReadError`). Không có câu trả lời."),
                  "003": (0, "v5 suy từ dữ kiện chưa đủ.")}
    assert v4 == {"001": (0, "v4 thiếu nhánh."), "002": (1, "Không có câu trả lời.")}


def test_runs_keep_the_saved_timing_cost_and_error_and_leave_out_rows_outside_the_dataset(verify):
    runs = imp.saved_runs("v5", {"retail_001", "retail_002"})
    assert [r.qid for r in runs] == ["001", "002"]
    ok, failed = runs
    assert (ok.question, ok.score, ok.error, ok.cost_usd) == ("Câu 001?", 1, None, 0.0108)
    assert (ok.end - ok.start).total_seconds() == 12.5
    assert ok.outputs["citations"] == [{"document_number": "254/2026/NĐ-CP", "structure_path": "Điều 7"}]
    assert (failed.error, failed.score, failed.outputs["answer"]) == ("ReadError", 0, "")
    assert ok.run_id == imp.saved_runs("v5", {"retail_001"})[0].run_id  # stable across imports
    assert ok.example_id == imp.example_id("smallbiz-supermarket-qa", "retail_001")


def test_an_error_reply_is_a_run_with_its_error_code(verify):
    write_run(verify / "FULL50_PROMPT_V2_FINISH_20261113/v2/retail_044.json", "Câu 44?", status="error")
    [run] = [r for r in imp.saved_runs("v2", {"retail_044"})]
    assert (run.error, run.score) == ("jev_unavailable", 0)


class FakeClient:
    def __init__(self):
        self.projects, self.runs, self.feedback, self.deleted = {}, [], [], []

    def has_project(self, name):
        return name in self.projects

    def delete_project(self, *, project_name):
        self.deleted.append(project_name)
        self.projects.pop(project_name)

    def read_dataset(self, *, dataset_name):
        return SimpleNamespace(id=f"id-{dataset_name}")

    def create_project(self, name, **kwargs):
        self.projects[name] = kwargs

    def create_run(self, name, inputs, run_type, **kwargs):
        self.runs.append(kwargs)

    def create_feedback(self, run_id, key, **kwargs):
        self.feedback.append((run_id, key, kwargs.get("score")))

    def flush(self):
        pass


def test_push_creates_one_experiment_on_the_dataset_and_does_not_duplicate_it(verify):
    client, runs = FakeClient(), imp.saved_runs("v5", {"retail_001", "retail_002", "retail_003"})
    assert imp.push(client, "v5", runs, replace=False) == "created"
    project = client.projects["supermarket-agent-v5-20261122"]
    assert project["reference_dataset_id"] == "id-smallbiz-supermarket-qa"
    assert [r["reference_example_id"] for r in client.runs] == [r.example_id for r in runs]
    assert [r["error"] for r in client.runs] == [None, "ReadError", None]
    first = client.runs[0]  # LangSmith refuses old start times: now, with the saved duration and date kept
    assert (first["end_time"] - first["start_time"]).total_seconds() == 12.5
    assert first["extra"]["metadata"]["answered_at"] == "2026-11-22T10:34:04+00:00"
    assert abs((first["start_time"] - imp.datetime.now(imp.UTC)).total_seconds()) < 60
    assert [s for _, k, s in client.feedback if k == "check_pass"] == [1, 0, 0]
    assert imp.push(client, "v5", runs, replace=False) == "exists, skipped" and len(client.runs) == 3
    assert imp.push(client, "v5", runs, replace=True) == "created"
    assert client.deleted == ["supermarket-agent-v5-20261122"]


REAL = imp.VERIFY / "FULL50_V4_V5_20261122"


@pytest.mark.skipif(not REAL.exists(), reason="docs/verification is git-ignored; the saved runs are local")
def test_real_grades_match_the_totals_recorded_in_the_summaries():
    v2, v4, v5 = (imp.grades(v) for v in ("v2", "v4", "v5"))
    assert sum(s for s, _ in v5.values()) == 27 and len(v5) == 42  # FULL50_V4_V5_20261122: v5 27/42
    assert sum(s for s, _ in v4.values()) == 24 and len(v4) == 32  # v4 24/32
    assert sum(s for s, _ in v2.values()) == 34 and len(v2) == 50  # 11/11 27/38 + 13/11 7/12
    early = {q: s for q, (s, _) in v2.items() if int(q) <= 42}
    assert sum(early.values()) == 29  # "v2 (mốc 11/11 + 13/11) 001-042: 29/42"
    both = [q for q in v5 if q not in {"040", "041"}]
    assert sorted(q for q in both if v5[q][0] and not v2[q][0]) == ["004", "022"]
    assert sorted(q for q in both if v2[q][0] and not v5[q][0]) == ["005", "018", "030", "034"]
