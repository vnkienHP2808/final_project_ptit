import json
import time
from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app import bootstrap
from app.config import Settings
from tests.eval import run_holdout as runner
from tests.eval.holdout_gate import PLAN, build_lock, validate_rows, verify_lock
from tests.eval.smoke_generators import Outcome
from tests.unit.test_holdout_gate import row


def test_atomic_artifact_write_retries_only_windows_rename_and_preserves_data(tmp_path, monkeypatch):
    original = runner.os.replace
    attempts = []
    def locked_twice(source, target):
        attempts.append((source, target))
        if len(attempts) < 3:
            error = PermissionError("temporary file lock")
            error.winerror = 32
            raise error
        original(source, target)
    monkeypatch.setattr(runner.os, "replace", locked_twice)
    monkeypatch.setattr(runner.time, "sleep", lambda _delay: None)
    path = tmp_path / "record.json"
    runner.atomic_write(path, {"recorded_cost": .5, "in_flight": "question-1"})
    assert len(attempts) == 3 and json.loads(path.read_text()) == {
        "recorded_cost": .5, "in_flight": "question-1"}
    assert not path.with_suffix(".json.tmp").exists()


def test_permanent_artifact_permission_error_is_bounded_and_keeps_recovery_file(tmp_path, monkeypatch):
    calls = []
    def locked(source, target):
        calls.append(1)
        error = PermissionError("persistent lock")
        error.winerror = 5
        raise error
    monkeypatch.setattr(runner.os, "replace", locked)
    monkeypatch.setattr(runner.time, "sleep", lambda _delay: None)
    path = tmp_path / "record.json"
    with pytest.raises(PermissionError):
        runner.atomic_write(path, {"recorded_cost": .5})
    assert len(calls) == 6 and json.loads(path.with_suffix(".json.tmp").read_text()) == {"recorded_cost": .5}


def approved_rows():
    rows = []
    for category, count in PLAN.items():
        for index in range(count):
            rows.append(
                row(
                    id=f"new_{len(rows)}",
                    query=f"Unique synthetic holdout {category} case {index}",
                    category=category,
                    family_id=f"{category}_{index // 2 if category == 'temporal_validity' else index}",
                    as_of_date="2031-01-01" if index % 2 else "2030-01-01",
                    must_refuse=category in {"out_of_scope", "insufficient_evidence"},
                    needs_clarification=category == "ambiguous",
                    expected_missing_field="revenue",
                )
            )
    return rows


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    settings = Settings(_env_file=None)
    data, previous, lock = (tmp_path / name for name in ("new.jsonl", "old.jsonl", "lock.json"))
    rows = approved_rows()
    data.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    previous.write_text(json.dumps({"id": "old", "query": "Old unrelated question"}), encoding="utf-8")
    lock.write_text(json.dumps(build_lock(data, previous, settings)), encoding="utf-8")
    monkeypatch.setattr(runner, "get_settings", lambda: settings)
    monkeypatch.setattr(runner, "get_session_factory", lambda: None)
    monkeypatch.setattr(runner, "corpus_snapshot", AsyncMock(return_value={"sha256": "stable"}))
    provider = Mock()
    monkeypatch.setattr(bootstrap, "get_retrieval_service", provider)
    return (
        SimpleNamespace(
            dataset=data,
            previous=previous,
            lock=lock,
            output=tmp_path / "new.run.json",
            run=False,
            preflight=False,
            model="fake/model",
            budget=0.5,
            resume=False,
        ),
        rows,
        provider,
    )


@pytest.mark.parametrize("change", ["category", "dates", "booleans"])
def test_plan_pairs_and_response_types_are_checked_before_lock(change):
    rows = approved_rows()
    validate_rows(rows, [])
    if change == "category":
        rows[0]["category"] = "out_of_scope"
    elif change == "dates":
        for r in rows:
            r["as_of_date"] = "2030-01-01"
    else:
        rows[0]["must_refuse"] = "false"
    with pytest.raises(ValueError):
        validate_rows(rows, [])


async def test_unreviewed_dataset_never_constructs_provider_or_reads_database(prepared):
    args, rows, provider = prepared
    rows[0]["review_status"] = "draft"
    args.dataset.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    args.run = True
    with pytest.raises(ValueError, match="review"):
        await runner.execute(args)
    provider.assert_not_called()
    runner.corpus_snapshot.assert_not_awaited()
    assert not args.output.exists()


async def test_offline_and_database_preflight_are_non_spending(prepared):
    args, _, provider = prepared
    assert (await runner.execute(args))["mode"] == "offline_validation"
    runner.corpus_snapshot.assert_not_awaited()
    args.preflight = True
    assert (await runner.execute(args))["mode"] == "read_only_preflight"
    provider.assert_not_called()
    assert not args.output.exists()
    assert not args.lock.with_suffix(".json.execution.json").exists()


def test_lock_detects_modified_data_config_and_hash(prepared):
    args, _, _ = prepared
    with pytest.raises(ValueError, match="differs"):
        verify_lock(args.dataset, args.previous, args.lock, Settings(_env_file=None, max_context_tokens=1234))
    saved = json.loads(args.lock.read_text())
    saved["sha256"] = "forged"
    args.lock.write_text(json.dumps(saved))
    with pytest.raises(ValueError, match="differs"):
        verify_lock(args.dataset, args.previous, args.lock, Settings(_env_file=None))


def fake_outcome(model, r, status="error", cost=0.5):
    return {
        **asdict(Outcome(model, r["id"], r["category"], status != "error", 0.2, 1, cost, 2, 3, status=status)),
        "trace_events": [{"estimated_cost": cost}],
        "family_id": r["family_id"],
    }


async def test_budget_resume_does_not_repeat_failed_ids_and_full_run_cannot_restart(prepared, monkeypatch):
    args, rows, provider = prepared
    args.run = True
    attempted = []

    async def evaluate(model, r, service, settings):
        attempted.append(r["id"])
        return fake_outcome(model, r)

    monkeypatch.setattr(runner, "evaluate_one", evaluate)
    first = await runner.execute(args)
    assert first["recorded"] == 1 and first["estimated_cost_usd"] == 0.5
    with pytest.raises(ValueError, match="already started"):
        await runner.execute(args)
    args.resume, args.budget = True, 100
    final = await runner.execute(args)
    assert final["recorded"] == 32 and final["operational_errors"] == 32
    assert attempted == [r["id"] for r in rows]
    with pytest.raises(ValueError, match="complete"):
        await runner.execute(args)


async def test_interrupted_inflight_call_is_not_repeated(prepared, monkeypatch):
    args, _, _ = prepared
    args.run = True
    monkeypatch.setattr(runner, "evaluate_one", AsyncMock(side_effect=RuntimeError("interrupted")))
    with pytest.raises(RuntimeError):
        await runner.execute(args)
    args.resume = True
    with pytest.raises(ValueError, match="in-flight"):
        await runner.execute(args)
    assert runner.evaluate_one.await_count == 1


async def test_corpus_mutation_invalidates_run(prepared, monkeypatch):
    args, _, _ = prepared
    args.run = True
    monkeypatch.setattr(runner, "evaluate_one", AsyncMock(side_effect=lambda m, r, s, cfg: fake_outcome(m, r)))
    runner.corpus_snapshot.side_effect = [{"sha256": "stable"}, {"sha256": "changed"}]
    with pytest.raises(ValueError, match="Corpus changed"):
        await runner.execute(args)
    assert json.loads(args.output.read_text(encoding="utf-8"))["corpus_changed"] is True


async def test_live_attempt_failure_retains_accrued_trace_cost_and_sanitizes_error(monkeypatch):
    monkeypatch.setattr(runner, "LLMGateway", lambda settings: SimpleNamespace(routes={}))

    async def fail(request, deps, trace):
        trace.record("rewrite_query", time.perf_counter(), input_tokens=12, output_tokens=7, estimated_cost=0.003)
        raise RuntimeError("Secret provider payload must not enter the artifact")

    monkeypatch.setattr(runner, "run_tax_qa", fail)
    outcome = await runner.evaluate_one("fake/model", approved_rows()[0], None, Settings(_env_file=None))
    assert outcome["status"] == "error" and outcome["cost_usd"] == 0.003
    assert outcome["tokens_in"] == 12 and outcome["tokens_out"] == 7
    assert outcome["trace_events"][0]["estimated_cost"] == 0.003
    assert "Secret provider" not in json.dumps(outcome)


async def test_existing_active_lease_blocks_a_second_process(prepared):
    args, _, provider = prepared
    args.run = True
    active = args.lock.with_suffix(".json.execution.json.active")
    active.write_text("other process", encoding="utf-8")
    with pytest.raises(FileExistsError):
        await runner.execute(args)
    provider.assert_not_called()
    assert active.read_text() == "other process" and not args.output.exists()


@pytest.mark.parametrize("suffix", [".json", ".json.execution.json", ".json.execution.json.active"])
async def test_output_cannot_overwrite_its_lock_or_ledger(prepared, suffix):
    args, _, provider = prepared
    args.run = True
    args.output = args.lock.with_suffix(suffix)
    with pytest.raises(ValueError, match="protected"):
        await runner.execute(args)
    provider.assert_not_called()
    runner.corpus_snapshot.assert_not_awaited()
