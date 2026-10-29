"""Replay saved failures with mocked HTTP, not a new provider accuracy measurement."""

import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
import respx
from pydantic import ValidationError

from app.config import Settings
from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.domain.query import pending_question, request_sources
from app.modules.tax_qa.domain.request_profiles import select_referenced_outputs
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.schemas import GoalAwareRewriteResult, ReferencedRewriteResult, RewriteResult
from app.shared.errors import LLMOutputError, LLMUnavailableError
from app.shared.tracing import TraceContext
from tests.conftest import TEST_BASE_URL, chat_completion_json
from tests.eval.request_routing import measure_case
from tests.unit.test_request_profiles import configured

SERVICE = Path(__file__).resolve().parents[2]
SAVED = SERVICE / "docs/verification/REQUEST_ROUTING_V10_LIVE_OTHER_20261026_224050.json"
RECORD = json.loads(SAVED.read_text(encoding="utf-8"))
ORIGINAL_CASES = SERVICE / "tests/eval/request_routing.cases.json"
CASES = {c["id"]: c for c in json.loads(ORIGINAL_CASES.read_text(encoding="utf-8"))["questions"]}
assert all(CASES[c["id"]]["question"] == c["question"] for c in RECORD["cases"])
FAILURES = [r for r in RECORD["outcomes"] if not r["matches_expected"]]
CHAT_URL = TEST_BASE_URL + "/chat/completions"
KINDS = {
    "rate": "rate_or_threshold",
    "calculation": "formula",
    "procedure": "documents",
    "eligibility": "eligibility",
    "general": "explanation",
}


def saved_raw(case):
    return next(e["output_excerpt"] for e in case["traces"] if e["node_name"] == "rewrite_query")


def repaired_fixture(case):
    return {
        "query": pending_question(case),
        "keywords": [],
        "search_queries": [],
        "requested_outputs": [{"kind": KINDS[t], "source_id": 1} for t in case["expected_types"]],
    }


def test_strict_is_opt_in_and_all_new_objects_forbid_extra_properties():
    schema = response_format_for(ReferencedRewriteResult)["json_schema"]
    assert schema["strict"] is True
    for item in (schema["schema"], *schema["schema"]["$defs"].values()):
        if item.get("type") == "object":
            assert item["additionalProperties"] is False
            assert set(item["required"]) == set(item["properties"])
    assert not response_format_for(RewriteResult)["json_schema"]["strict"]
    assert not response_format_for(GoalAwareRewriteResult)["json_schema"]["strict"]


@pytest.mark.parametrize("failure", FAILURES, ids=lambda x: x["id"])
def test_all_eleven_saved_failures_are_explicit_schema_errors_now(failure):
    with pytest.raises(ValidationError):
        ReferencedRewriteResult.model_validate_json(saved_raw(failure))


@pytest.mark.parametrize("field", ["query", "keywords", "search_queries", "requested_outputs"])
def test_no_required_field_can_disappear_into_a_default(field):
    raw = repaired_fixture(CASES["rr_rate_4b"])
    raw.pop(field)
    with pytest.raises(ValidationError) as exc:
        ReferencedRewriteResult.model_validate(raw)
    assert any(e["type"] == "missing" and e["loc"] == (field,) for e in exc.value.errors())


@pytest.mark.parametrize(
    "output",
    [
        {"kind": "rate_or_threshold", "source_id": 1, "evidence": "mấy phần trăm"},
        {"Kind": "rate_or_threshold", "source_id": 1},
        {"kind": "rate_or_threshold", "source_id": "1"},
        {"kind": "rate_or_threshold", "source_id": True},
    ],
)
def test_nested_contract_rejects_extra_fields_wrong_names_and_coercion(output):
    raw = repaired_fixture(CASES["rr_rate_4b"])
    raw["requested_outputs"] = [output]
    with pytest.raises(ValidationError):
        ReferencedRewriteResult.model_validate(raw)


@pytest.mark.parametrize("failure", FAILURES, ids=lambda x: x["id"])
@respx.mock
async def test_saved_failures_enter_one_repair_and_annotated_repair_can_proceed(failure, gateway):
    case = CASES[failure["id"]]
    route = respx.post(CHAT_URL).mock(
        side_effect=[
            httpx.Response(200, json=chat_completion_json(saved_raw(failure))),
            httpx.Response(200, json=chat_completion_json(json.dumps(repaired_fixture(case), ensure_ascii=False))),
        ]
    )
    d = configured()
    d.gateway = gateway
    trace = TraceContext()
    result = await make_nodes(d, trace)["rewrite_query"](case)
    assert route.call_count == 2
    assert result["request_types"] == case["expected_types"]
    assert result["request_classification_status"] == "resolved"
    repair = next(json.loads(e.output_excerpt) for e in trace.events if e.node_name == "structured_output_repair")
    assert repair["outcome"] == "repaired" and repair["errors"]
    for call in route.calls:
        assert json.loads(call.request.read())["response_format"]["json_schema"]["strict"]
    message = json.loads(route.calls[1].request.read())["messages"][-1]["content"]
    assert "requested_outputs" in message and "query" in message


@respx.mock
async def test_schema_failure_after_repair_is_not_reported_as_uncertain(gateway):
    case = CASES["rr_rate_product"]
    route = respx.post(CHAT_URL).mock(return_value=httpx.Response(200, json=chat_completion_json('{"query":"x"}')))
    result = await measure_case(case, gateway, Settings(_env_file=None))
    assert route.call_count == 2
    assert result["actual_types"] == ["general"]
    assert result["classification_status"] == "schema_error" and not result["classification_valid"]
    assert not result["matches_expected"] and result["schema_repairs"][0]["outcome"] == "schema_error"


@respx.mock
async def test_provider_error_during_repair_keeps_initial_usage_and_separate_status(gateway):
    gateway.routes["rewrite"] = replace(gateway.routes["rewrite"], fallback=None)
    gateway.settings.llm_max_retries = 0
    respx.post(CHAT_URL).mock(
        side_effect=[
            httpx.Response(200, json=chat_completion_json('{"query":"x"}')),
            httpx.Response(503, json={"error": "busy"}),
        ]
    )
    result = await measure_case(CASES["rr_rate_4b"], gateway, Settings(_env_file=None))
    assert result["classification_status"] == "provider_error"
    assert not result["classification_valid"]
    assert result["schema_repairs"][0]["outcome"] == "provider_error"
    assert any(e["node_name"] == "rewrite_query" and e["input_tokens"] > 0 for e in result["traces"])


def test_vat_evidence_is_resolved_from_user_text_without_model_paraphrase():
    case = CASES["rr_rate_vat"]
    result = select_referenced_outputs([{"kind": "rate_or_threshold", "source_id": 1}], request_sources(case))
    assert result["classification_status"] == "resolved" and result["request_types"] == ["rate"]
    assert result["requested_outputs"][0]["evidence"] == case["question"]
    assert "mấy phần trăm" in result["requested_outputs"][0]["evidence"]
    assert "bao nhiêu phần trăm" not in result["requested_outputs"][0]["evidence"]


def test_request_sources_exclude_assistant_and_unrelated_old_topic():
    followup = CASES["rr_followup_rate"]
    sources = request_sources(followup)
    assert [s["text"] for s in sources] == [followup["history"][0]["content"], "Cho doanh nghiệp"]
    assert request_sources(CASES["rr_new_topic"]) == [{"source_id": 1, "text": CASES["rr_new_topic"]["question"]}]


def test_repeated_clarifications_keep_pending_user_turns_after_previous_completed_topic():
    clarification = "Anh/chị đang hỏi cho doanh nghiệp hay hộ, cá nhân kinh doanh?"
    state = {
        "question": "Cho doanh nghiệp",
        "history": [
            {"role": "user", "content": "Một chủ đề cũ."},
            {"role": "assistant", "content": "Đã xử lý chủ đề cũ."},
            {"role": "user", "content": "Mở thêm địa điểm thì hồ sơ nào?"},
            {"role": "assistant", "content": clarification},
            {"role": "user", "content": "Loại hình của tôi?"},
            {"role": "assistant", "content": clarification},
        ],
    }
    texts = [item["text"] for item in request_sources(state)]
    assert texts == ["Mở thêm địa điểm thì hồ sơ nào?", "Loại hình của tôi?", "Cho doanh nghiệp"]
    assert all(text in pending_question(state) for text in texts)


def test_reference_provenance_does_not_claim_semantic_kind_correctness():
    sources = [{"source_id": 1, "text": "Thuế suất bao nhiêu phần trăm?"}]
    result = select_referenced_outputs([{"kind": "monetary_amount", "source_id": 1}], sources)
    # Shape/reference validity cannot prove that the model chose the right meaning.
    assert result["classification_status"] == "resolved" and result["request_types"] == ["calculation"]


@pytest.mark.parametrize("failure", [LLMOutputError("bad schema"), LLMUnavailableError("down")])
async def test_errors_do_not_inflate_general_class_matches(failure):
    d = configured()

    def fail(_):
        raise failure

    d.gateway.set("rewrite", fail)
    case = {"id": "unclear", "question": "Phần này là sao?", "expected_types": ["general"]}
    result = await measure_case(case, d.gateway, Settings(_env_file=None))
    assert result["label_matches_expected"]
    assert not result["matches_expected"] and not result["classification_valid"]


@pytest.mark.parametrize(
    "outputs",
    [
        [],
        [{"kind": "formula", "source_id": 999}],
        [{"kind": "formula", "source_id": 1}, {"kind": "documents", "source_id": 999}],
    ],
)
async def test_uncertain_invalid_and_partial_have_different_measurement_statuses(outputs):
    case = {"id": "c", "question": "Công thức nào?", "expected_types": ["calculation"]}
    d = configured()
    d.gateway.set(
        "rewrite", {"query": case["question"], "keywords": [], "search_queries": [], "requested_outputs": outputs}
    )
    result = await measure_case(case, d.gateway, Settings(_env_file=None))
    expected_status = "uncertain" if not outputs else ("invalid_reference" if len(outputs) == 1 else "partial")
    assert result["classification_status"] == expected_status
    assert result["classification_valid"] is (not outputs)
    assert not result["matches_expected"]


async def test_an_explicit_empty_output_is_a_valid_uncertain_result():
    d = configured()
    d.gateway.set("rewrite", {"query": "Phần này?", "keywords": [], "search_queries": [], "requested_outputs": []})
    result = await measure_case(
        {"id": "u", "question": "Phần này?", "expected_types": ["general"]}, d.gateway, Settings(_env_file=None)
    )
    assert result["classification_status"] == "uncertain" and result["matches_expected"]
