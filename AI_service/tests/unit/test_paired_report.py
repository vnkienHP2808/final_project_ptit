"""Offline comparison rejects confounded or partially judged experiments."""

import copy
import hashlib
import json

import pytest

from tests.eval.paired_report import validate_judge, validate_pair, write_report


def pair(n=2):
    baseline = {
        "complete": True,
        "corpus_changed": False,
        "corpus_after": {"sha256": "same"},
        "manifest": {
            "models": ["answer-model"],
            "versions": ["v4"],
            "prompts": {"answer": "same"},
            "runtime_prompt_versions": {"support": "v5"},
            "source_sha256": {"source.py": "hash"},
            "dataset_sha256": "gold",
            "corpus": {"sha256": "same"},
            "settings": {"enable_jev": False, "jev_model": "jev-1.14"},
        },
        "outcomes": [{"question_id": f"q{i}", "status": "answered", "citations": [{"label": "C1"}]} for i in range(n)],
        "scores": {
            "answer-model": {
                "cites_expected_doc": "0.5",
                "quotes_verbatim": "2/2",
                "latency_mean_s": 1,
                "cost_total_usd": 0.01,
            }
        },
    }
    jev = copy.deepcopy(baseline)
    jev["manifest"]["settings"]["enable_jev"] = True
    return baseline, jev


@pytest.mark.parametrize("control", ["source_sha256", "dataset_sha256", "prompts", "models", "settings"])
def test_changed_controls_cannot_be_attributed_to_jev(control):
    baseline, jev = pair()
    jev["manifest"][control] = {"different": True} if control != "models" else ["different"]
    with pytest.raises(ValueError):
        validate_pair(baseline, jev, expected_questions=2)


def test_only_the_explicit_jev_switch_may_differ():
    validate_pair(*pair(), expected_questions=2)


def test_duplicate_question_ids_cannot_make_a_full_experiment():
    baseline, jev = pair()
    jev["outcomes"][1]["question_id"] = "q0"
    with pytest.raises(ValueError):
        validate_pair(baseline, jev, expected_questions=2)


def test_complete_attempts_flag_does_not_hide_missing_ragas_judgments(tmp_path):
    baseline, _ = pair()
    source = tmp_path / "source.json"
    source.write_text(json.dumps(baseline), encoding="utf-8")
    judge = {
        "complete": True,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "judged": [{"id": "q0"}],
    }
    with pytest.raises(ValueError, match="coverage incomplete"):
        validate_judge(source, baseline, judge)


def test_report_for_full_50_is_built_only_from_matching_saved_inputs(tmp_path):
    paths = [tmp_path / name for name in ["baseline.json", "jev.json"]]
    sources = pair(50)
    judge_paths = []
    for path, source in zip(paths, sources, strict=True):
        path.write_text(json.dumps(source), encoding="utf-8")
        judge = {
            "complete": True,
            "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "judge": "same-gemini",
            "prompts": {"verify": "same"},
            "max_tokens": 4096,
            "judged": [{"id": f"q{i}"} for i in range(50)],
            "summary": {"faithfulness": {"mean": 0.9, "n": 50}, "answer_relevancy": {"mean": 0.8, "n": 50}},
        }
        judge_path = path.with_name(path.stem + "_judge.json")
        judge_path.write_text(json.dumps(judge), encoding="utf-8")
        judge_paths.append(judge_path)
    output = tmp_path / "report.md"
    write_report(*paths, *judge_paths, output)
    assert "0.9; 50" in output.read_text(encoding="utf-8")
