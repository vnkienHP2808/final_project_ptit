"""Offline judge protocol and resume guarantees, with no provider requests."""

import hashlib
import json

import pytest

from app.config import Settings
from app.shared.errors import LLMUnavailableError
from tests.conftest import FakeEmbeddingService, FakeLLMGateway
from tests.eval import saved_ragas


def source_file(tmp_path, count=1):
    path = tmp_path / "answers.json"
    data = {
        "complete": True,
        "corpus_changed": False,
        "outcomes": [
            {
                "model": "synthetic-answer",
                "question_id": f"q{i}",
                "status": "answered",
                "answer": "Kết luận tổng hợp [C1].",
                "caveats": [],
                "citations": [{"label": "C1"}],
                "retrieval": {
                    "expanded": [
                        {"document_number": "SYNTHETIC", "structure_path": "Điều 1", "content": "Nguồn tổng hợp."}
                    ]
                },
            }
            for i in range(count)
        ],
    }
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(
        saved_ragas,
        "load_rows",
        lambda split: [{"id": f"q{i}", "query": f"Câu hỏi {i}?", "as_of_date": "2031-01-01"} for i in range(2)],
    )
    monkeypatch.setattr(saved_ragas, "get_settings", lambda: Settings(_env_file=None))
    return source_file(tmp_path), tmp_path / "judge.json"


def gateway(verdict_id=1):
    result = FakeLLMGateway(
        {
            "judge": [
                {"claims": [{"id": 1, "text": "Kết luận tổng hợp."}]},
                {"verdicts": [{"id": verdict_id, "supported": True, "reason": "Nguồn trực tiếp."}]},
                {"questions": ["Câu 1?", "Câu 2?", "Câu 3?"], "noncommittal": False},
            ]
        }
    )
    result.routes = {}
    return result


async def test_offline_judge_uses_captured_context_and_only_judge_calls(inputs):
    source, output = inputs
    before = source.read_bytes()
    provider = gateway()
    result = await saved_ragas.run_saved_judge(source, output, gateway=provider, embedder=FakeEmbeddingService())
    assert result["complete"] is True and result["source_questions"] == 1
    assert result["summary"]["faithfulness"]["mean"] == 1.0
    assert source.read_bytes() == before
    assert [c["task"] for c in provider.calls] == ["judge", "judge", "judge"]
    assert "Nguồn tổng hợp" in provider.calls[1]["user"] and "Câu hỏi 0" in provider.calls[1]["user"]


async def test_resume_keeps_successful_verdicts_and_previous_failure_history(inputs, tmp_path):
    source, output = inputs
    source = source_file(tmp_path, count=2)
    original_verdict = {"id": "q0", "faithfulness": 0.0, "answer_relevancy": 0.25, "cost_usd": 0.1}
    old = tmp_path / "old_judge.json"
    old.write_text(
        json.dumps(
            {
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "judge": saved_ragas.JUDGE_MODEL,
                "prompts": saved_ragas.PROMPTS,
                "judged": [original_verdict],
                "failures": [{"id": "q1", "error_type": "ProviderFailure"}],
                "cost_usd_estimated": 0.12,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    before = old.read_bytes()
    provider = gateway()
    result = await saved_ragas.run_saved_judge(
        source, output, resume_from=old, gateway=provider, embedder=FakeEmbeddingService()
    )
    assert result["judged"][0] == original_verdict and len(result["judged"]) == 2
    assert result["prior_failure_history"][0]["id"] == "q1" and old.read_bytes() == before
    assert len(provider.calls) == 3 and "Câu hỏi 1" in provider.calls[1]["user"]
    assert result["total_cost_usd"] == 0.12


async def test_incomplete_verdict_ids_are_not_counted_as_faithful(inputs):
    source, output = inputs
    result = await saved_ragas.run_saved_judge(source, output, gateway=gateway(99), embedder=FakeEmbeddingService())
    assert result["complete"] is False and result["judged"] == []
    assert result["pending_ids"] == ["q0"] and result["failures"][0]["error_type"] == "ValueError"


async def test_first_provider_failure_stops_new_calls_and_keeps_pending_ids(inputs, tmp_path):
    source, output = inputs
    source = source_file(tmp_path, 2)

    def unavailable(_user):
        raise LLMUnavailableError("synthetic provider failure")

    provider = FakeLLMGateway({"judge": unavailable})
    provider.routes = {}
    result = await saved_ragas.run_saved_judge(source, output, gateway=provider, embedder=FakeEmbeddingService())
    assert result["pending_ids"] == ["q0", "q1"] and len(provider.calls) == 1
    assert result["complete"] is False


@pytest.mark.parametrize("change", ["source", "judge", "prompts"])
def test_resume_rejects_changed_inputs_or_judge_protocol(inputs, tmp_path, change):
    source, output = inputs
    body = {
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "judge": saved_ragas.JUDGE_MODEL,
        "prompts": saved_ragas.PROMPTS,
        "judged": [],
    }
    key = {"source": "source_sha256", "judge": "judge", "prompts": "prompts"}[change]
    body[key] = {} if change == "prompts" else "changed"
    old = tmp_path / "old.json"
    old.write_text(json.dumps(body), encoding="utf-8")
    with pytest.raises(ValueError, match="mismatch"):
        saved_ragas.prepare(source, output, saved_ragas.JUDGE_MODEL, old)
    assert not output.exists()


def test_full_golden_split_contains_all_50_questions():
    from tests.eval.compare_generators import load_rows

    assert len(load_rows("all")) == len(load_rows("dev")) + len(load_rows("test")) == 50


def test_run_eval_all_50_dispatches_same_offline_judge_protocol(monkeypatch):
    import sys
    from unittest.mock import AsyncMock

    from tests.eval import compare_generators, run_eval

    compare, judge = AsyncMock(), AsyncMock()
    monkeypatch.setattr(compare_generators, "main_async", compare)
    monkeypatch.setattr(saved_ragas, "run_saved_judge", judge)
    monkeypatch.setattr(
        sys, "argv", ["run_eval", "--mode", "jev", "--split", "all", "--tag", "synthetic_new", "--ragas"]
    )
    run_eval.main()
    assert compare.await_args.args[3] == "all" and compare.await_args.args[-1] == "jev"
    assert judge.await_args.args[0].name == "compare_generators_all_synthetic_new.json"
    assert judge.await_args.kwargs["judge"] == "anthropic/claude-haiku-5.5"


def test_judge_only_command_does_not_invoke_graph_or_http(monkeypatch, tmp_path):
    import sys
    from unittest.mock import AsyncMock

    from tests.eval import run_eval

    judge, chat = AsyncMock(), AsyncMock()
    monkeypatch.setattr(saved_ragas, "run_saved_judge", judge)
    monkeypatch.setattr(run_eval, "ask_all", chat)
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_eval", "--judge-source", str(tmp_path / "source.json"), "--judge-output", str(tmp_path / "out.json")],
    )
    run_eval.main()
    judge.assert_awaited_once()
    chat.assert_not_called()


async def test_metrics_use_captured_top_five_not_the_citation_list(monkeypatch):
    from unittest.mock import AsyncMock

    from tests.eval import compare_generators

    monkeypatch.setattr(compare_generators, "gold_articles", AsyncMock(return_value={"gold": ("SYNTHETIC", "Điều 1")}))
    rows = [
        {
            "id": "q0",
            "source_chunk_ids": ["gold"],
            "must_refuse": False,
            "needs_clarification": False,
            "expected_doc": "SYNTHETIC",
            "secondary_docs": [],
        }
    ]
    outcome = {
        "model": "answer",
        "question_id": "q0",
        "ok": True,
        "answer": "Kết luận.",
        "status": "answered",
        "latency_s": 1,
        "cost_usd": 0,
        "citations": [],
        "quotes_verbatim": 0,
        "n_citations": 0,
        "retrieval_recorded": True,
        "retrieval": {
            "candidates": [
                {"chunk_id": "other", "document_number": "OTHER", "structure_path": "Điều 2"},
                {"chunk_id": "gold", "document_number": "SYNTHETIC", "structure_path": "Điều 1 > Khoản 1"},
            ]
        },
    }
    result = (await compare_generators.score_outcomes([outcome], rows))["answer"]
    assert result["recall_chunk_at5"].startswith("1.00") and result["mrr_chunk_at5"].startswith("0.50")
    assert result["cites_expected_doc"].startswith("0.00")


async def test_graph_evaluation_stops_after_a_provider_failure_instead_of_spending_on_the_next_id(monkeypatch):
    from unittest.mock import AsyncMock, Mock

    from tests.eval import compare_generators
    from tests.eval.smoke_generators import Outcome

    failed = Outcome(
        "synthetic/model", "q0", "single_clause", False, 1, 0, 0, 0, 0, status="error", error="jev_unavailable"
    )
    run = AsyncMock(return_value=failed)
    monkeypatch.setattr(compare_generators, "run_one", run)
    monkeypatch.setattr(compare_generators, "save", Mock())
    store = []
    reason = await compare_generators.run_model(
        "synthetic/model",
        [
            {"id": "q0", "category": "single_clause"},
            {"id": "q1", "category": "single_clause"},
        ],
        None,
        store,
        1.0,
        use_jev=True,
    )
    assert len(store) == 1 and run.await_count == 1
    assert reason.startswith("provider_unavailable")
