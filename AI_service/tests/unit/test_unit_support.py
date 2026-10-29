"""A provider verdict has one truth source; backend derives aggregate fields."""

import pytest
from pydantic import ValidationError

from app.modules.tax_qa.workflows.request_coverage import coverage_schema
from app.modules.tax_qa.workflows.unit_support import unit_support_schema


def raw():
    return {"claim_evidence": [{"item_id": 1, "supported": True, "citation_indices": [1], "reason": ""},
                               {"item_id": 2, "supported": False, "citation_indices": [],
                                "reason": "The quote concerns another entity."}],
            "caveat_evidence": [], "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": []}


def schema():
    return unit_support_schema(((1,), (2,)), (), ("C1", "C2"))


def test_derived_aggregate_fields_cannot_disagree_with_item_verdicts():
    result = schema().model_validate(raw()).to_workflow_result()
    assert result.checked_claims == [1, 2] and result.unsupported_claims == [2]
    assert result.claim_evidence[1]["reason"] == "The quote concerns another entity."
    assert not result.claim_evidence[1]["supported"]
    assert "unsupported_claims" not in schema().model_json_schema()["properties"]
    assert "checked_claims" not in schema().model_json_schema()["properties"]


def test_optimistic_unit_coverage_is_derived_as_unverified_from_failed_item_not_retried():
    bound = coverage_schema(schema(), "first and second", [], 2, units=(("U1", "first"), ("U2", "second")))
    value = raw()
    value["request_checks"] = [{"unit_id": f"U{i}", "request_quote": q, "status": "answered",
                                "claim_ids": [i], "label": "", "quote": ""}
                               for i, q in ((1, "first"), (2, "second"))]
    result = bound.model_validate(value).to_workflow_result()
    assert result.request_checks[0]["status"] == "answered"
    assert result.request_checks[1]["status"] == "unverified"
    assert result.request_checks[1]["claim_ids"] == [] and result.unsupported_claims == [2]


def test_unit_request_quote_is_filled_by_the_backend_and_not_asked_on_the_wire():
    from app.infrastructure.llm.gateway import response_format_for

    bound = coverage_schema(schema(), "first and second", [], 2, units=(("U1", "first"), ("U2", "second")))
    wire = response_format_for(bound)["json_schema"]["schema"]
    check = wire["$defs"]["UnitRequestCheck"]
    assert "request_quote" not in check["properties"] and "request_quote" not in check["required"]
    value = raw()
    value["request_checks"] = [{"unit_id": f"U{i}", "status": "answered", "claim_ids": [i], "label": "", "quote": ""}
                               for i in (1, 2)]
    result = bound.model_validate(value).to_workflow_result()
    assert [c["request_quote"] for c in result.request_checks] == ["first", "second"]
    value["request_checks"][0]["request_quote"] = "not the unit"  # a model that still writes it is still checked
    with pytest.raises(ValidationError):
        bound.model_validate(value)


def test_reported_decisive_condition_cannot_leave_a_claim_supported():
    value = raw()
    value["omitted_conditions"] = [{"claim_id": 1, "label": "C1", "quote": "A real decisive condition in source.",
                                    "reason": "This changes the conclusion."}]
    result = schema().model_validate(value).to_workflow_result()
    assert result.unsupported_claims == [1, 2]
    assert not result.claim_evidence[0]["supported"]


@pytest.mark.parametrize("mutation", ["duplicate", "missing", "unbound", "no_reason", "redundant"])
def test_invalid_verdict_does_not_pass(mutation):
    value = raw()
    if mutation == "duplicate":
        value["claim_evidence"][1]["item_id"] = 1
    elif mutation == "missing":
        value["claim_evidence"].pop()
    elif mutation == "unbound":
        value["claim_evidence"][0]["citation_indices"] = [2]
    elif mutation == "no_reason":
        value["claim_evidence"][1]["reason"] = ""
    else:
        value["unsupported_claims"] = []
    with pytest.raises(ValidationError):
        schema().model_validate(value)
