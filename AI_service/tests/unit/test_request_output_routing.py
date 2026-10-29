"""Check output-goal contracts and provenance; these do not score model decisions."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.request_profiles import select_request_outputs
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.schemas import GoalAwareRewriteResult, RequestedOutput
from app.shared.tracing import TraceContext
from tests.eval.request_routing import CASES, measure_case, prepare_case
from tests.unit.test_request_profiles import configured as active_configured

SERVICE = Path(__file__).resolve().parents[2]


def configured(*args, **kwargs):
    # These tests document v10 provenance and its historical failure modes.
    return replace(active_configured(*args, **kwargs), prompts=PromptVersions(rewrite="v10"))


@pytest.mark.parametrize(
    ("kind", "question", "expected"),
    [
        ("rate_or_threshold", "Áp dụng thuế suất bao nhiêu phần trăm?", "rate"),
        ("rate_or_threshold", "Ngưỡng doanh thu là bao nhiêu tỷ đồng?", "rate"),
        ("monetary_amount", "Số tiền thuế phải nộp là bao nhiêu?", "calculation"),
        ("formula", "Công thức tính tỷ lệ tăng số tiền thuế là gì?", "calculation"),
        ("formula", "Tính giá vốn theo công thức nào?", "calculation"),
        ("documents", "Hồ sơ nào cần lưu?", "procedure"),
        ("deadline", "Hạn nộp khi nào?", "procedure"),
        ("steps", "Nộp hồ sơ ở đâu?", "procedure"),
        ("eligibility", "Có được khấu trừ hết không?", "eligibility"),
        ("explanation", "Doanh thu và thu nhập khác nhau thế nào?", "general"),
    ],
)
def test_mapping_uses_declared_output_not_numbers_or_percentage_keyword(kind, question, expected):
    # The declared kind is a fixture, not a model prediction.
    selected = select_request_outputs([{"kind": kind, "evidence": question}], question)
    assert selected["request_types"] == [expected]
    assert not selected["rejected_outputs"]


def test_mixed_goals_preserve_order_deduplicate_types_and_reject_invented_evidence():
    question = "Áp dụng mức nào và công thức tính tiền thuế ra sao?"
    goals = [
        {"kind": "rate_or_threshold", "evidence": "Áp dụng mức nào"},
        {"kind": "formula", "evidence": "công thức tính tiền thuế"},
        {"kind": "monetary_amount", "evidence": "tính tiền thuế"},
        {"kind": "documents", "evidence": "cần hồ sơ gì"},
    ]
    selected = select_request_outputs(goals, question)
    assert selected["request_types"] == ["rate", "calculation"]
    assert selected["rejected_outputs"] == [{**goals[-1], "reason": "not_grounded_in_current_user_request"}]


def test_provenance_does_not_claim_semantic_validation():
    # A wrong semantic label with a real quote can still pass the provenance check.
    # This must be caught in the separate live classification measurement.
    selected = select_request_outputs(
        [{"kind": "monetary_amount", "evidence": "bao nhiêu phần trăm"}], "Thuế suất bao nhiêu phần trăm?"
    )
    assert selected["request_types"] == ["calculation"]


@pytest.mark.parametrize(
    "goals", [[], [{"kind": "formula", "evidence": ""}], [{"kind": "bogus", "evidence": "Thuế suất?"}]]
)
def test_unusable_outputs_fall_back_to_general_without_choosing_calculation(goals):
    assert select_request_outputs(goals, "Thuế suất?")["request_types"] == ["general"]


def test_goal_schema_rejects_unknown_kinds_and_empty_evidence():
    for raw in ({"kind": "calculation", "evidence": "tính tiền"}, {"kind": "formula", "evidence": ""}):
        with pytest.raises(ValidationError):
            RequestedOutput.model_validate(raw)


async def test_replay_saved_wrong_v9_label_cannot_silently_drive_v10_profile():
    saved = json.loads(
        (SERVICE / "docs/verification/CIT_RATE_V12_LIVE_20261026_221808.json").read_text(encoding="utf-8")
    )
    event = next(e for e in saved["traces"] if e["node"] == "rewrite_query")
    raw = json.loads(event["output_excerpt"])
    assert raw["request_types"] == ["calculation", "general"]
    d = configured()
    d.gateway.set("rewrite", raw)
    trace = TraceContext()
    state = {"question": saved["request"]["question"], "history": []}
    selected = await make_nodes(d, trace)["rewrite_query"](state)
    assert selected["request_types"] == ["general"]  # Missing new goals is uncertainty, not a repaired prediction.
    assert selected["rewritten_query"]  # Retrieval remains available.
    assert d.gateway.calls[0]["schema"] == "GoalAwareRewriteResult"


async def test_goal_evidence_may_come_from_pending_user_question_but_not_assistant():
    d = configured()
    goals = [{"kind": "rate_or_threshold", "evidence": "thuế suất nào"}, {"kind": "formula", "evidence": "công thức"}]
    d.gateway.set("rewrite", {"query": "Thuế suất doanh nghiệp?", "requested_outputs": goals})
    state = {
        "question": "Cho doanh nghiệp",
        "history": [
            {"role": "user", "content": "Doanh thu năm trước 2,5 tỷ áp dụng thuế suất nào?"},
            {
                "role": "assistant",
                "content": "Anh/chị đang hỏi cho doanh nghiệp hay hộ, cá nhân kinh doanh? Công thức có liên quan.",
            },
        ],
    }
    trace = TraceContext()
    selected = await make_nodes(d, trace)["rewrite_query"](state)
    assert selected["request_types"] == ["rate"]
    detail = json.loads(trace.events[-1].output_excerpt)
    assert detail["requested_outputs"] == goals[:1]
    assert detail["rejected_outputs"][0]["kind"] == "formula"


async def test_evidence_from_generated_rewrite_or_old_topic_is_rejected():
    d = configured()
    d.gateway.set(
        "rewrite",
        {
            "query": "Tính tiền thuế theo công thức nào?",
            "requested_outputs": [{"kind": "formula", "evidence": "công thức nào"}],
        },
    )
    state = {
        "question": "Giờ hỏi hồ sơ cần lưu?",
        "history": [
            {"role": "user", "content": "Tính tiền thuế theo công thức nào?"},
            {"role": "assistant", "content": "Cần xác định khoản thu nhập."},
        ],
    }
    selected = await make_nodes(d, None)["rewrite_query"](state)
    assert selected["request_types"] == ["general"]


async def test_historical_v9_can_still_be_replayed_explicitly():
    d = configured()
    d = replace(d, prompts=PromptVersions(rewrite="v9"))
    d.gateway.set("rewrite", {"query": "Thuế suất?", "request_types": ["rate"]})
    result = await make_nodes(d, None)["rewrite_query"]({"question": "Thuế suất?"})
    assert result["request_types"] == ["rate"]
    assert d.gateway.calls[0]["schema"] == "RequestAwareRewriteResult"


async def test_router_only_measurement_calls_no_answer_or_retrieval_and_preserves_wrong_result():
    case = json.loads(CASES.read_text(encoding="utf-8"))["questions"][0]
    d = configured()
    d.gateway.set(
        "rewrite",
        GoalAwareRewriteResult(
            query=case["question"], requested_outputs=[{"kind": "monetary_amount", "evidence": "bao nhiêu phần trăm"}]
        ),
    )
    measured = await measure_case(case, d.gateway, Settings(_env_file=None), version="v10")
    assert measured["actual_types"] == ["calculation"] and not measured["matches_expected"]
    assert [c["task"] for c in d.gateway.calls] == ["rewrite"]


def test_prepared_eval_retains_utf8_and_does_not_inject_expected_answers_in_model_input():
    cases = json.loads(CASES.read_text(encoding="utf-8"))["questions"]
    assert len(cases) == 24 and len({c["id"] for c in cases}) == 24
    case = cases[0]
    prepared = prepare_case(case)
    assert case["question"] in prepared["user"]
    assert "expected_types" not in prepared["system"] + prepared["user"]
    assert "requested_outputs" in prepared["system"]
    assert prepared["expected_types"] == ["rate"]


def test_default_cli_prepares_prompts_without_loading_provider_settings(tmp_path, monkeypatch):
    from tests.eval import request_routing

    def forbidden():
        raise AssertionError("Offline mode must not initialize provider settings")

    monkeypatch.setattr(request_routing, "get_settings", forbidden)
    target = tmp_path / "prepared.json"
    monkeypatch.setattr("sys.argv", ["request_routing", "--out", str(target)])
    request_routing.main()
    record = json.loads(target.read_text(encoding="utf-8"))
    assert record["status"] == "prepared_offline" and not record["paid_mode"]
    assert record["outcomes"] == [] and record["quality_score"] is None


def test_cli_cannot_default_to_a_full_paid_batch(tmp_path, monkeypatch):
    from tests.eval import request_routing

    target = tmp_path / "run.json"
    monkeypatch.setattr("sys.argv", ["request_routing", "--live", "--out", str(target)])
    with pytest.raises(SystemExit) as exc:
        request_routing.main()
    assert exc.value.code == 2 and not target.exists()


def test_cli_refuses_overwriting_old_evidence_before_paid_calls(tmp_path, monkeypatch):
    from tests.eval import request_routing

    target = tmp_path / "run.json"
    target.write_text("original", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["request_routing", "--live", "--ids", "rr_saved_rate_cit", "--out", str(target)])
    with pytest.raises(FileExistsError):
        request_routing.main()
    assert target.read_text(encoding="utf-8") == "original"
