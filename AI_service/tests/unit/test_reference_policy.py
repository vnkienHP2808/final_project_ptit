"""Temporal source versions must not be required simultaneously, or dropped for retrieval failures."""

import json
from unittest.mock import AsyncMock

import pytest

from tests.eval.reference_policy import VERSION, scope_for


def reference(document="NEW", start=None, end=None, **kw):
    return {
        "document_number": document,
        "structure_path": "Điều 2 > Khoản 1",
        "document_from": start,
        "document_to": end,
        "chunk_from": None,
        "chunk_to": None,
        **kw,
    }


def question(**kw):
    return {
        "id": "synthetic",
        "as_of_date": "2031-01-01",
        "source_chunk_ids": ["old", "new"],
        "expected_doc": "NEW",
        "secondary_docs": ["OLD"],
        "must_refuse": False,
        "needs_clarification": False,
        **kw,
    }


def test_effective_date_boundary_selects_new_version_without_rewriting_gold():
    row = question()
    scope = scope_for(row, {"old": reference("OLD", end="2031-01-01"), "new": reference(start="2031-01-01")})
    assert scope["applicable_chunk_ids"] == ["new"] and scope["contextual_chunk_ids"] == ["old"]
    assert scope["required_documents"] == ["NEW"]
    assert row["source_chunk_ids"] == ["old", "new"] and row["secondary_docs"] == ["OLD"]


def test_historical_question_requires_old_version():
    scope = scope_for(
        question(as_of_date="2030-12-31", expected_doc="OLD", secondary_docs=["NEW"]),
        {"old": reference("OLD", end="2031-01-01"), "new": reference(start="2031-01-01")},
    )
    assert scope["applicable_chunk_ids"] == ["old"] and scope["required_documents"] == ["OLD"]


def test_chunk_and_document_intervals_both_apply():
    meta = {"old": reference("OLD", end="2032-01-01", chunk_to="2031-01-01"), "new": reference()}
    assert scope_for(question(), meta)["contextual_chunk_ids"] == ["old"]


def test_unknown_dates_keep_reference_in_denominator():
    scope = scope_for(question(), {"old": reference("OLD"), "new": reference()})
    assert set(scope["applicable_chunk_ids"]) == {"old", "new"}
    assert set(scope["unknown_interval_chunk_ids"]) == {"old", "new"}


@pytest.mark.parametrize("unused", [{"tax_types": []}, {"embedding_model": "wrong"}, {"status": "superseded"}])
def test_bad_tags_vector_or_status_cannot_make_gold_easier(unused):
    scope = scope_for(question(), {"old": reference("OLD", **unused), "new": reference()})
    assert set(scope["applicable_chunk_ids"]) == {"old", "new"}


def test_missing_reference_is_a_preflight_error():
    with pytest.raises(ValueError, match="Missing reference"):
        scope_for(question(), {"new": reference()})


def test_wrong_primary_date_is_a_preflight_error_instead_of_an_easier_denominator():
    with pytest.raises(ValueError, match="Primary gold"):
        scope_for(question(), {"old": reference("OLD"), "new": reference(start="2032-01-01")})


def test_unmapped_secondary_document_remains_required():
    scope = scope_for(question(secondary_docs=["UNMAPPED"]), {"old": reference("OLD"), "new": reference()})
    assert scope["required_documents"] == ["NEW", "UNMAPPED"]


def test_invalid_metadata_interval_is_not_silently_excluded():
    with pytest.raises(ValueError, match="Invalid stored"):
        scope_for(question(), {"old": reference("OLD", "2032-01-01", "2031-01-01"), "new": reference()})


async def test_scores_keep_legacy_and_applicable_metrics_side_by_side(monkeypatch):
    from tests.eval import compare_generators

    monkeypatch.setattr(
        compare_generators,
        "gold_articles",
        AsyncMock(return_value={"old": ("OLD", "Điều 2"), "new": ("NEW", "Điều 2")}),
    )
    row = question()
    policy = {
        "version": VERSION,
        "questions": {
            "synthetic": scope_for(
                row, {"old": reference("OLD", end="2031-01-01"), "new": reference(start="2031-01-01")}
            )
        },
    }
    outcome = {
        "model": "fake",
        "question_id": "synthetic",
        "ok": True,
        "status": "answered",
        "latency_s": 1,
        "cost_usd": 0,
        "quotes_verbatim": 1,
        "n_citations": 1,
        "citations": [{"document_number": "NEW", "structure_path": "Điều 2"}],
        "retrieval_recorded": True,
        "retrieval": {"candidates": [{"chunk_id": "new", "document_number": "NEW", "structure_path": "Điều 2"}]},
    }
    result = (await compare_generators.score_outcomes([outcome], [row], policy))["fake"]
    assert result["recall_chunk_at5"].startswith("0.50")
    assert result["recall_applicable_chunk_at5"].startswith("1.00")
    assert result["cites_all_source_docs"].startswith("0.00")
    assert result["cites_all_applicable_source_docs"].startswith("1.00")


def test_paired_comparison_rejects_different_date_policies():
    from tests.eval.paired_report import validate_pair
    from tests.unit.test_paired_report import pair

    baseline, jev = pair()
    baseline["manifest"]["reference_policy"] = {"sha256": "one"}
    jev["manifest"]["reference_policy"] = {"sha256": "two"}
    with pytest.raises(ValueError, match="Reference date policy"):
        validate_pair(baseline, jev, expected_questions=2)


async def test_bad_primary_reference_stops_before_paid_generation(monkeypatch, tmp_path):
    from unittest.mock import Mock

    from app.config import Settings
    from tests.eval import compare_generators

    monkeypatch.setattr(compare_generators, "OUT", tmp_path / "never-created.json")
    monkeypatch.setattr(compare_generators, "HERE", tmp_path)
    monkeypatch.setattr(compare_generators, "load_rows", lambda split: [question()])
    monkeypatch.setattr(compare_generators, "load_done", lambda: [])
    monkeypatch.setattr(compare_generators, "get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(compare_generators, "replay_manifest", lambda *args: {"sha256": "unused"})
    monkeypatch.setattr(compare_generators, "get_session_factory", Mock())
    monkeypatch.setattr(compare_generators, "corpus_snapshot", AsyncMock(return_value={"sha256": "corpus"}))
    monkeypatch.setattr(compare_generators, "prepare_policy", AsyncMock(side_effect=ValueError("Primary gold invalid")))
    generate = AsyncMock()
    monkeypatch.setattr(compare_generators, "run_model", generate)
    with pytest.raises(ValueError, match="Primary gold"):
        await compare_generators.main_async(["fake"], 1.0, False, "dev", "")
    generate.assert_not_awaited()


async def test_saved_graph_errors_and_false_scope_refusals_stay_in_retrieval_denominator(monkeypatch, tmp_path):
    from tests.eval import compare_generators, reference_policy

    golden = tmp_path / "golden_qa.jsonl"
    golden.write_text(json.dumps(question()) + "\n", encoding="utf-8")
    source = tmp_path / "source.json"
    source.write_text(
        json.dumps(
            {
                "evaluation_kind": "end_to_end",
                "manifest": {"dataset_sha256": reference_policy.hashlib.sha256(golden.read_bytes()).hexdigest()},
                "outcomes": [{"question_id": "synthetic", "status": "out_of_scope", "retrieval": {}}],
            }
        ),
        encoding="utf-8",
    )
    original = source.read_bytes()
    monkeypatch.setattr(compare_generators, "HERE", tmp_path)
    monkeypatch.setattr(
        reference_policy,
        "prepare_policy",
        AsyncMock(return_value={"version": VERSION, "questions": {"synthetic": {"contextual_chunk_ids": []}}}),
    )
    scorer = AsyncMock(return_value={})
    monkeypatch.setattr(compare_generators, "score_outcomes", scorer)
    await reference_policy.rescore(source, tmp_path / "new-score.json")
    rescored = scorer.call_args.args[0][0]
    assert rescored["retrieval_recorded"] is True and rescored["retrieval"]["candidates"] == []
    assert source.read_bytes() == original
