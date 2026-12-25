"""Case sufficiency is distinct from quote support; all tests use local fixtures/fake gateways."""

import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import quote_in_source, source_quote_blocks, source_quote_choices
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.conversation_memory import completed_memory, resolve_conversation
from app.modules.tax_qa.domain.query import focused_request
from app.modules.tax_qa.workflows.case_resolution import (
    CaseAssessment,
    bound_case_answer,
    fact_sources,
    validate_assessments,
)
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import current_prompt_versions
from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes
from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.request_units import bound_unit_schema
from app.modules.tax_qa.workflows.support_certificate import certificate, reuse_certificate
from app.modules.tax_qa.workflows.support_contract import GroundedSupportResult
from app.shared.tracing import TraceContext
from tests.unit.test_request_units import rewrite
from tests.unit.test_strict_answer_wire import assert_strict_objects
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, retrieved

FIXTURE = Path(__file__).parents[1] / "fixtures/product_case_failure_20261028.json"


def state():
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    s = fixture["state"]
    s.update(on_date=date(2026, 10, 28), request_types=["rate"], retry_count=0)
    uid = s["history"][0]["message_id"]
    s["conversation_resolution"] = {"mode": "follow_up", "related_turn_ids": [uid],
        "task": {"root_turn_ids": [uid]}, "active_facts": []}
    s["answer"] = {**fixture["baseline_response"], "evidence_bindings": {"claims": [[1], [2]],
                      "caveats": [[3, 4, 1]]}}
    return s


def condition(s=None, field="product_form"):
    s = s or state()
    source = next((c, q) for c in s["context_chunks"] for q in source_quote_choices(c["content"])
                  if "chưa chế biến" in q and len(q) >= 12)
    return {"field": field, "state": "unknown", "facts": [], "label": source[0]["label"], "quote": source[1],
            "reason": "Dạng hàng và mức chế biến quyết định nhánh áp dụng; chưa có dữ kiện xác nhận."}


def assessment(s=None, status="missing_facts"):
    return {"unit_id": "U1", "status": status, "rule_evidence": [],
            "conditions": [condition(s)] if status == "missing_facts" else [],
            "reason": "Cần đối chiếu đủ nguồn và dữ kiện trước khi chọn mức thuế cho sản phẩm."}


def raw_clarification(s=None):
    return {"statements": [], "caveats": [], "confidence": .3, "needs_clarification": True,
            "missing_field": "product_form", "insufficient_context": False,
            "case_assessments": [wire_check(assessment(s), s or state())]}


def wire_ref(ref, s):
    choices = next(c.get("quote_choices", source_quote_blocks(c["content"]))
                   for c in s["context_chunks"] if c["label"] == ref["label"])
    index = next(i for i, q in enumerate(choices, 1) if quote_in_source(ref["quote"], q))
    return {**{k: v for k, v in ref.items() if k != "quote"}, "quote_index": index}


def wire_check(check, s):
    return {**check, "rule_evidence": [wire_ref(ref, s) for ref in check["rule_evidence"]],
            "conditions": [wire_ref(ref, s) for ref in check["conditions"]]}


def verdict(s=None, status="missing_facts"):
    s = s or state()
    check = assessment(s, status)
    if status == "resolved":
        check["rule_evidence"] = [{k: s["answer"]["citations"][0][k] for k in ("label", "quote")}]
    return {"claim_evidence": [{"item_id": i, "supported": True, "citation_indices": [i], "reason": ""}
                               for i in (1, 2)],
        "caveat_evidence": [{"item_id": 1, "supported": True, "citation_indices": [3, 4, 1], "reason": ""}],
        "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": [],
        "request_checks": [{"unit_id": "U1", "request_quote": s["question"], "status": "answered",
                            "claim_ids": [1, 2], "label": "", "quote": ""}], "case_checks": [wire_check(check, s)]}


def configured(gateway=None):
    d = deps(gateway or base_gateway(), None)
    d.prompts = PromptVersions(rewrite="v18", answer="v16", support="v16")
    return d


def test_flag_selects_new_versions_and_legacy_flag_keeps_prior_versions():
    # intent v5 (TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES, Báo cáo 9.123) is a separate flag: kept off here
    plain = {"_env_file": None, "tax_qa_prompts_without_test_examples": False}
    assert current_prompt_versions(Settings(**plain, tax_qa_case_resolution_enabled=True)) == (
        current_prompt_versions(Settings(**plain)).__class__(rewrite="v18", answer="v16", support="v16"))
    assert current_prompt_versions(Settings(**plain, tax_qa_request_units_enabled=True)).rewrite == "v17"


def test_case_rewrite_requires_intent_per_unit_without_breaking_legacy_schema():
    value = rewrite()
    s = {"current_turn_id": "u0", "question": "hóa đơn và kê khai thuế"}
    bound_unit_schema(s).model_validate(value)
    with pytest.raises(ValidationError, match="application_intent"):
        bound_unit_schema(s, case_resolution=True).model_validate(value)
    for unit in value["units"]:
        unit["application_intent"] = "apply_to_case"
    assert len(bound_unit_schema(s, case_resolution=True).model_validate(value).units) == 2


@pytest.mark.parametrize("question", ["Thế còn nhập khẩu?", "Nếu mang hàng này từ nước ngoài về thì sao?",
    "Mặt hàng ấy khi nhập về chịu mức nào?", "Vậy trường hợp nhập hàng thì tính sao?"])
async def test_same_failure_family_asks_decisive_fact_without_publishing_provisional_rate(question):
    s = state()
    s["question"] = question
    s["request_units"][0]["request_quote"] = question
    gateway = base_gateway(answer=raw_clarification(s))
    result = await generation_nodes(configured(gateway), None)["generate_with_citation"](s)
    assert result["answer"]["needs_clarification"] and not result["answer"]["answer"]
    public = await decision_nodes(configured(), None)["escalation_check"]({**s, **result})
    assert public["response"]["status"] == "needs_clarification"
    assert public["response"]["clarification"] == clarification_for("product_form")
    assert len(gateway.calls) == 1 and gateway.calls[0]["task"] == "answer"


async def test_real_failed_answer_is_not_completed_merely_because_all_claims_are_supported():
    s = state()
    gateway = base_gateway(verify=verdict(s))
    trace = TraceContext()
    update = await make_nodes(configured(gateway), trace)["verify_support"](s)
    assert update["answer"]["needs_clarification"]
    assert update["answer"]["missing_field"] == "product_form"
    assert not update["answer"]["answer"] and update["validation_error"] is None
    assert update["citation_check"]["request_checks"][0]["status"] == "unverified"
    assert update["support_certificate"] == {}
    assert len(gateway.calls) == 1  # No second generator/judge call just to ask the missing field.
    assert any(e.node_name == "case_verification" for e in trace.events)


async def test_final_recheck_after_pruning_cannot_bypass_case_gate():
    s = state()
    s["retry_count"] = 1
    result = await make_nodes(configured(base_gateway(verify=verdict(s))), None)["verify_kept"](s)
    assert result["answer"]["needs_clarification"]
    assert not result["answer"]["answer"]


@pytest.mark.parametrize("jev", [False, True])
async def test_typed_case_contract_owns_clarification_without_duplicate_precheck(jev):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.modules.tax_qa.workflows.nodes.jev import decorate
    from app.modules.tax_qa.workflows.nodes.understanding import make_nodes as understanding_nodes
    d = configured()
    d.settings = d.settings.model_copy(update={"detect_missing_info": True})
    nodes = understanding_nodes(d, None)
    if jev:
        d.jev = SimpleNamespace(jev_route_and_guard=AsyncMock(side_effect=AssertionError("Redundant precheck")))
        nodes = decorate({**nodes, "classify_intent": None, "verify_support": None, "verify_kept": None}, d, None)
    assert await nodes["check_missing"](state()) == {}
    assert d.gateway.calls == []
    if jev:
        d.jev.jev_route_and_guard.assert_not_awaited()


async def test_rate_request_retrieval_keeps_rate_facet_instead_of_drifting_to_tax_base():
    from app.modules.tax_qa.workflows.nodes.retrieval import make_nodes as retrieval_nodes
    s = state()
    unit = s["request_units"][0]
    unit.update(requested_kinds=["rate_or_threshold"], fallback_query="Thuế GTGT hàng nhập khẩu",
                tax_type="VAT", keywords=["trà xanh", "nhập khẩu"])
    service = FakeRetrieval([retrieved("a", .9)])
    d = deps(base_gateway(), service)
    await retrieval_nodes(d, None)["retrieve"](s)
    assert "Mức thuế suất" in service.search_calls[0]["query"]
    assert "không chịu thuế" in service.search_calls[0]["query"]
    s["request_units"][0]["requested_kinds"] = ["formula"]
    await retrieval_nodes(d, None)["retrieve"](s)
    assert "Mức thuế suất" not in service.search_calls[1]["query"]


@pytest.mark.parametrize("intent", ["formula", "legal_threshold", "documents"])
def test_general_questions_do_not_require_product_classification(intent):
    s = state()
    s["request_units"][0]["application_intent"] = "general_rule"
    check = assessment(s, "not_required")
    validate_assessments([CaseAssessment.model_validate(check)], s)
    raw = raw_clarification(s)
    raw.update(needs_clarification=False, missing_field=None, case_assessments=[wire_check(check, s)],
               statements=[{"text": "Nguyên tắc có nguồn được hỏi.",
                            "evidence": [{"label": "C1", "quote_index": 1}]}])
    assert bound_case_answer(s).model_validate(raw).needs_clarification is False


def test_resolved_cannot_hide_an_unknown_fact_it_becomes_the_question():
    # Formerly a schema error (and a paid repair); the decision is now derived, only towards asking.
    s, raw = state(), raw_clarification()
    check = raw["case_assessments"][0]
    check["status"] = "resolved"
    check["rule_evidence"] = [wire_ref(s["answer"]["citations"][0], s)]
    raw.update(needs_clarification=False, missing_field=None)
    result = bound_case_answer(s).model_validate(raw)
    assert result.case_assessments[0].status == "missing_facts"
    assert result.needs_clarification and result.missing_field == check["conditions"][0]["field"]
    assert result.statements == [] and result.caveats == []


@pytest.mark.parametrize("mutation", ["unbound_fact", "name_as_processing", "false_quote",
    "skip_unit", "identity_again", "not_required_case", "resolved_without_source"])
def test_case_contract_rejects_unjustified_or_inconsistent_decisions(mutation):
    s, raw = state(), raw_clarification()
    check = raw["case_assessments"][0]
    if mutation in {"unbound_fact", "name_as_processing"}:
        check["conditions"][0].update(state="known", facts=[{
            "source_id": "user:invented" if mutation == "unbound_fact" else "erp:2:name", "quote": "Tra xanh"}])
        check["status"] = "resolved"
        check["rule_evidence"] = [wire_ref(s["answer"]["citations"][0], s)]
    elif mutation == "false_quote":
        check["conditions"][0]["quote_index"] = 99999
    elif mutation == "skip_unit":
        check["unit_id"] = "U99"
    elif mutation == "identity_again":
        check["conditions"][0]["field"] = "product"
        raw["missing_field"] = "product"
    elif mutation == "not_required_case":
        check.update(status="not_required", conditions=[])
    else:
        check.update(status="resolved", conditions=[])
    with pytest.raises(ValidationError):
        bound_case_answer(s).model_validate(raw)


async def test_valid_missing_fact_decision_discards_provisional_draft_without_paid_repair():
    s = state()
    raw = raw_clarification(s)
    raw["statements"] = [{"text": "Một phần nháp không được công bố khi đang cần dữ kiện.",
                          "evidence": [{"label": "C1", "quote_index": 1}]}]
    gateway = base_gateway(answer=raw)
    result = await generation_nodes(configured(gateway), None)["generate_with_citation"](s)
    assert result["answer"]["needs_clarification"]
    assert result["answer"]["answer"] == "" and result["answer"]["citations"] == []
    assert len(gateway.calls) == 1


def test_confirmed_product_fact_can_resolve_and_correction_hides_superseded_value():
    s = state()
    s["question"] = "Trà chỉ được phơi khô, không pha chế."
    known = condition(s)
    known.update(state="known", facts=[{"source_id": "user:case-replay-current", "quote": s["question"]}])
    check = assessment(s, "resolved")
    check.update(conditions=[known], rule_evidence=[{"label": known["label"], "quote": known["quote"]}])
    validate_assessments([CaseAssessment.model_validate(check)], s)
    uid = s["history"][0]["message_id"]
    text = s["history"][0]["content"]
    s["conversation_memory"]["facts"] = [{"field": "product_form", "quote": text,
        "source_turn_id": uid, "superseded_by": "replacement"}]
    assert text not in fact_sources(s)["user:" + uid]


async def test_missing_sources_get_existing_bounded_retrieval_repair_then_safe_outcome():
    for retry in (0, 1):
        s = state()
        s["retry_count"] = retry
        update = await make_nodes(configured(base_gateway(verify=verdict(s, "source_missing"))), None)[
            "verify_support"](s)
        if retry == 0:
            assert update["retrieval_repair_units"] == ["U1"] and update["validation_error"]
        else:
            assert update["answer"]["insufficient_context"] and update["validation_error"] is None


def test_new_strict_schema_closes_nested_case_objects_before_live_call():
    assert_strict_objects(response_format_for(bound_case_answer(state()))["json_schema"]["schema"])


def test_case_decision_edit_invalidates_support_certificate():
    s = state()
    answer = s["answer"]
    check = assessment(s, "resolved")
    answer["case_assessments"] = [check]
    result = GroundedSupportResult(checked_claims=[1, 2], unsupported_claims=[], unsupported=[],
        claim_evidence=[{"item_id": i, "supported": True} for i in (1, 2)],
        caveat_evidence=[{"item_id": 1, "supported": True}], request_checks=[], case_checks=[check])
    saved = certificate(answer, result, s["context_chunks"])
    assert reuse_certificate(saved, answer, s["context_chunks"])
    changed = deepcopy(answer)
    changed["case_assessments"][0]["status"] = "missing_facts"
    assert reuse_certificate(saved, changed, s["context_chunks"]) is None


def test_slot_reply_cannot_relabel_an_unresolved_concrete_task_as_general_rule():
    s = state()
    s.pop("conversation_resolution")
    s["question"] = "Trà chỉ phơi khô."
    uid = s["history"][0]["message_id"]
    s["history"][-1]["content"] = clarification_for("product_form")
    s["history"][-1]["conversation_state"]["requests"][-1]["task"]["pending_field"] = "product_form"
    s["conversation_memory"]["requests"][0]["request_units"] = [{"unit_id": "U1",
        "request_quote": s["history"][0]["content"], "source_turn_id": uid, "application_intent": "apply_to_case"}]
    from app.modules.tax_qa.workflows.request_units import unit_sources
    source_id = next(u["source_id"] for u in unit_sources(s) if u["source_turn_id"] == uid)
    value = {"query": "Thuế GTGT trà khô nhập khẩu", "keywords": [], "search_queries": [], "requested_outputs": [],
        "conversation": {"mode": "clarification", "related_turn_ids": [uid], "fact_ids": [], "facts": [],
                         "tax_type": "VAT", "inherit_date_from": None},
        "units": [{"source_id": source_id, "query": "Thuế GTGT trà khô nhập khẩu",
            "fallback_query": "Thuế GTGT nông sản sơ chế nhập khẩu", "tax_type": "VAT", "keywords": [],
            "application_intent": "general_rule"}]}
    with pytest.raises(ValidationError, match="preserve the original request"):
        bound_unit_schema(s, case_resolution=True).model_validate(value)


def test_import_followup_pending_goal_is_not_replaced_by_original_domestic_goal():
    s = state()
    uid = s["history"][0]["message_id"]
    s["request_units"][0]["source_turn_id"] = s["current_turn_id"]
    s["conversation_resolution"] = resolve_conversation(s, {"mode": "follow_up", "related_turn_ids": [uid],
        "fact_ids": [], "facts": [], "tax_type": "VAT", "inherit_date_from": None})
    memory = completed_memory(s, {"status": "needs_clarification", "clarification": clarification_for("product_form")})
    assert memory["requests"][-1]["task"]["root_turn_ids"] == [uid]
    assert memory["requests"][-1]["task"]["pending_request_turn_ids"] == ["case-replay-current"]
    history = [*s["history"], {"role": "user", "message_id": "case-replay-current", "content": s["question"]},
        {"role": "assistant", "content": clarification_for("product_form"), "conversation_state": memory}]
    current = {"question": "Lá trà chỉ phơi khô, chưa pha chế.", "current_turn_id": "u3", "history": history,
               "conversation_memory": memory}
    focus = focused_request(current)
    assert "Thế còn nhập khẩu?" in focus["question"] and "bán trong nước" not in focus["question"]
    from app.modules.tax_qa.workflows.request_units import unit_sources
    source_id = next(u["source_id"] for u in unit_sources(current) if u["source_turn_id"] == "case-replay-current")
    value = {"query": "Thuế GTGT trà khô nhập khẩu", "keywords": [], "search_queries": [], "requested_outputs": [],
        "conversation": {"mode": "clarification", "related_turn_ids": ["case-replay-current"], "fact_ids": [],
                         "facts": [], "tax_type": "VAT", "inherit_date_from": None},
        "units": [{"source_id": source_id, "query": "Thuế GTGT trà khô nhập khẩu",
            "fallback_query": "Thuế GTGT nông sản sơ chế nhập khẩu", "tax_type": "VAT", "keywords": [],
            "application_intent": "apply_to_case"}]}
    assert bound_unit_schema(current, case_resolution=True).model_validate(value).units[0].source_id == source_id


@pytest.mark.parametrize("optimized", [False, True])
async def test_full_graph_missing_attribute_then_confirmed_fact_completes_same_task(optimized):
    source = "Hàng hóa chưa chế biến áp dụng quy tắc A. Hàng hóa đã chế biến áp dụng quy tắc B."
    history, memory = [], {}
    for index, question in enumerate(("Mặt hàng này chịu thuế thế nào?", "Hàng chỉ phơi khô, chưa chế biến."), 1):
        current_id = f"u{index}"
        s = {"current_turn_id": current_id, "question": question, "history": history,
             "conversation_memory": memory, "selected_products": [], "on_date": date(2026, 10, 28),
             "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case"}],
             "context_chunks": [{"label": "C1", "content": source}]}
        cond = {"field": "product_form", "state": "unknown" if index == 1 else "known", "label": "C1",
                "quote": "Hàng hóa chưa chế biến áp dụng quy tắc A.", "reason": "Dạng hàng quyết định quy tắc.",
                "facts": [] if index == 1 else [{"source_id": "user:u2", "quote": question}]}
        check = {"unit_id": "U1", "status": "missing_facts" if index == 1 else "resolved",
                 "rule_evidence": [] if index == 1 else [{"label": "C1", "quote": cond["quote"]}],
                 "conditions": [cond], "reason": "Đối chiếu quy định với dạng hàng."}
        answer = {"statements": [] if index == 1 else [{"text": "Hàng hóa của anh áp dụng quy tắc A.",
                  "evidence": [{"label": "C1", "quote_index": 1}]}], "confidence": .8,
                  "needs_clarification": index == 1, "missing_field": "product_form" if index == 1 else None,
                  "case_assessments": [wire_check(check, s)]}
        from app.modules.tax_qa.workflows.request_units import unit_sources
        original_id = current_id if index == 1 else "u1"
        source_id = next(u["source_id"] for u in unit_sources(s) if u["source_turn_id"] == original_id)
        gateway = base_gateway(answer=answer, rewrite={"query": "Quy tắc cho hàng chưa chế biến", "keywords": [],
            "search_queries": [], "requested_outputs": [], "conversation": {"mode": "new_topic" if index == 1 else
                "clarification", "related_turn_ids": [] if index == 1 else ["u1"], "facts": [], "fact_ids": [],
                "tax_type": "VAT", "inherit_date_from": None}, "units": [{"source_id": source_id,
                    "query": "Quy tắc cho hàng chưa chế biến", "fallback_query": "Phân loại hàng theo mức chế biến",
                    "tax_type": "VAT", "keywords": [], "application_intent": "apply_to_case",
                    # rewrite v19 (optimized) with legal_query on by default answers this field too (Báo cáo 9.121)
                    **({"legal_query": "Quy tắc áp dụng cho hàng hóa chưa qua chế biến"} if optimized else {})}]})
        if index == 2:
            gateway.set("verify", {"claim_evidence": [{"item_id": 1, "supported": True,
                "citation_indices": [1], "reason": ""}], "caveat_evidence": [], "source_conflicts": [],
                "unresolved_conditions": [], "omitted_conditions": [], "case_checks": [wire_check(check, s)],
                "request_checks": [{"unit_id": "U1", "request_quote": history[0]["content"], "status": "answered",
                                    "claim_ids": [1], "label": "", "quote": ""}]})
        class Retrieval(FakeRetrieval):
            async def hybrid_search(self, *args, **kwargs):
                return self.candidates
        d = deps(gateway, Retrieval([retrieved("fake", .9, content=source)]))
        d.settings = d.settings.model_copy(update={"tax_qa_case_resolution_enabled": True,
                                                  "tax_qa_latency_optimization_enabled": optimized})
        result = await run_tax_qa({"session_id": "test-case", "question": question, "history": history,
                                  "conversation_memory": memory, "current_turn_id": current_id}, d)
        assert result["status"] == ("needs_clarification" if index == 1 else "answered")
        memory = result["_conversation_state"]
        assert memory["requests"][-1]["task"]["root_turn_ids"] == ["u1"]
        assert sum(c["task"] == "rewrite" for c in gateway.calls) == 1
        assert sum(c["task"] == "answer" for c in gateway.calls) == 1
        history += [{"role": "user", "message_id": current_id, "content": question},
                    {"role": "assistant", "content": result.get("clarification") or result["answer"],
                     "conversation_state": memory}]
