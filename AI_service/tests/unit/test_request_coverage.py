"""Omitted requested work is distinct from an unsupported written claim."""

import pytest
from pydantic import ValidationError

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.request_coverage import coverage_schema
from app.modules.tax_qa.workflows.support_contract import statement_support_schema
from tests.unit.test_statement_grounding import CONTEXT, SOURCE, state, verdict
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps

QUESTION = "Cho biết mức thuế và thủ tục kê khai?"


def raw_checks(status="missing"):
    return [{"request_quote": "mức thuế", "status": "answered", "claim_ids": [1, 2],
             "label": "", "quote": ""},
            {"request_quote": "thủ tục kê khai", "status": status, "claim_ids": [],
             "label": "C1" if status == "missing" else "",
             "quote": SOURCE if status == "missing" else ""}]


def raw(status="missing"):
    return {**verdict(), "request_checks": raw_checks(status)}


def schema():
    return coverage_schema(statement_support_schema(((1,), (2,)), ((1,),)), QUESTION, CONTEXT, 2)


@pytest.mark.parametrize("mutation", ["fake_request", "fake_source", "fake_quote", "bad_claim", "empty", "duplicate"])
def test_invalid_coverage_is_repaired_by_provider_contract(mutation):
    value = raw()
    if mutation == "fake_request":
        value["request_checks"][0]["request_quote"] = "Unasked topic"
    elif mutation == "fake_source":
        value["request_checks"][1]["label"] = "C999"
    elif mutation == "fake_quote":
        value["request_checks"][1]["quote"] = "This quotation does not exist in any source."
    elif mutation == "bad_claim":
        value["request_checks"][0]["claim_ids"] = [9]
    elif mutation == "empty":
        value["request_checks"] = []
    else:
        value["request_checks"].append(value["request_checks"][0])
    with pytest.raises(ValidationError):
        schema().model_validate(value)


def test_workflow_preserves_coverage_and_strict_provider_schema():
    parsed = schema().model_validate(raw()).to_workflow_result()
    assert parsed.request_checks == raw_checks()
    assert "request_checks" in schema().model_json_schema()["required"]


def test_checker_cannot_merge_or_skip_preselected_parts():
    bound = coverage_schema(statement_support_schema(((1,), (2,)), ((1,),)), QUESTION, CONTEXT, 2,
                            ("mức thuế", "thủ tục kê khai"))
    value = raw()
    value["request_checks"] = [{**value["request_checks"][0], "request_quote": QUESTION}]
    with pytest.raises(ValidationError, match="without merging"):
        bound.model_validate(value)


@pytest.mark.parametrize("status,retry,should_retry", [("missing", 0, True), ("missing", 1, False),
                                                       ("source_missing", 0, False)])
async def test_bounded_coverage_retry_and_visible_limits(status, retry, should_retry):
    d = deps(base_gateway(verify=raw(status)), FakeRetrieval([]))
    d.prompts = PromptVersions(support="v14")
    current = {**state(), "question": QUESTION, "retry_count": retry, "session_id": "coverage-test",
               "request_parts": ["mức thuế", "thủ tục kê khai"],
               "context_chunks": [{**c, "chunk_id": "test-chunk"} for c in CONTEXT],
               "conversation_resolution": {"mode": "follow_up", "related_turn_ids": [], "active_facts": []}}
    checked = await make_nodes(d, None)["verify_support"](current)
    assert bool(checked["validation_error"]) == should_retry
    assert len(d.gateway.calls) == 1
    assert checked["citation_check"]["request_coverage_checked"]
    if not should_retry:
        response = (await decision_nodes(d, None)["escalation_check"]({**current, **checked}))["response"]
        assert any("thủ tục kê khai" in c for c in response["caveats"])
        assert response["needs_expert"]
        assert response["confidence"] < d.settings.escalation_confidence


@pytest.mark.parametrize("report", [{}, {"request_coverage_checked": True, "claims_failed": 1}])
async def test_unchecked_or_trimmed_answer_cannot_look_complete(report):
    d = deps(base_gateway(), FakeRetrieval([]))
    current = {**state(), "session_id": "coverage-test", "request_parts": ["thủ tục kê khai"],
               "citation_check": report, "context_chunks": [{**c, "chunk_id": "test-chunk"} for c in CONTEXT]}
    response = (await decision_nodes(d, None)["escalation_check"](current))["response"]
    assert any("Chưa xác minh đầy đủ" in c for c in response["caveats"])
    assert response["needs_expert"]
