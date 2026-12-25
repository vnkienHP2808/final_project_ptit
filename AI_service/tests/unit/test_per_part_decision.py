"""Per-part decisions (spec 2026-10-30): one outcome per request unit, then composed."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.clarification import CASE_ANSWER_STYLE, PER_PART_ANSWER_STYLE
from app.modules.tax_qa.workflows.case_resolution import (
    CASE_INSTRUCTIONS,
    PER_PART_CASE_INSTRUCTIONS,
    bound_case_answer,
)
from app.modules.tax_qa.workflows.nodes import current_prompt_versions
from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
from app.modules.tax_qa.workflows.per_part import no_source_caveats, unit_outcomes, violating_claims
from app.modules.tax_qa.workflows.statement_answer import render_statement_answer, retain_statement_evidence
from app.modules.tax_qa.workflows.unit_support import unit_support_schema
from tests.unit.test_strict_answer_wire import assert_strict_objects
from tests.unit.test_tax_qa_graph import base_gateway, deps


def flags(**extra):
    # rewrite v20 (TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES, Báo cáo 9.123) is a separate flag: kept off here
    return Settings(_env_file=None, tax_qa_case_resolution_enabled=True,
                    tax_qa_latency_optimization_enabled=True, tax_qa_prompts_without_test_examples=False, **extra)


def test_flag_selects_answer_v19_and_support_v18():
    versions = current_prompt_versions(flags(tax_qa_per_part_decision_enabled=True))
    assert (versions.rewrite, versions.answer, versions.support) == ("v19", "v19", "v18")


def test_flag_off_keeps_current_versions():
    assert current_prompt_versions(flags()).answer == "v17"
    assert current_prompt_versions(flags(tax_qa_contextual_clarification_enabled=True)).answer == "v18"
    assert current_prompt_versions(flags()).support == "v17"


def test_every_version_gate_that_knows_v18_answer_knows_v19():
    import re
    from pathlib import Path
    root = Path(__file__).parents[2] / "app/modules/tax_qa/workflows/nodes"
    for path in root.glob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if re.search(r'answer.*\{[^}]*"v18"', line) and "v19" not in line:
                raise AssertionError(f"{path.name}: answer gate without v19: {line.strip()}")
            if re.search(r'support.*\{[^}]*"v17"', line) and '"v18"' not in line:
                raise AssertionError(f"{path.name}: support gate without v18: {line.strip()}")


LOSS = "Hàng hóa bị tổn thất không được bồi thường thì được khấu trừ thuế giá trị gia tăng đầu vào."
OTHER = "Thuế suất 10% áp dụng đối với hàng hóa, dịch vụ không thuộc trường hợp khác."
CHUNKS = [{"label": "C1", "chunk_id": "k1", "document_number": "18/VBHN-BTC", "structure_path": "Điều 14",
           "content": LOSS + " " + OTHER, "quote_choices": [LOSS, OTHER]}]


def part_state(**extra):
    return {"question": "Thực phẩm hết hạn phải tiêu hủy thì có được khấu trừ thuế GTGT đầu vào không?",
            "current_turn_id": "u1", "context_chunks": CHUNKS,
            "request_units": [{"unit_id": "U1", "request_quote": "có được khấu trừ thuế GTGT đầu vào không",
                               "application_intent": "apply_to_case"}], **extra}


def resolved_case():
    return {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote_index": 1}],
            "conditions": [], "reason": "Nguồn quy định hàng tổn thất không được bồi thường."}


def statement(**extra):
    return {"text": "Thực phẩm hết hạn phải tiêu hủy thuộc hàng hóa bị tổn thất không được bồi thường.",
            "evidence": [{"label": "C1", "quote_index": 1}], "unit_id": "U1",
            "application": {"label": "C1", "quote_index": 1, "case_quote": "Thực phẩm hết hạn phải tiêu hủy",
                            "reasoning": "Hàng hết hạn phải hủy là hàng hóa bị tổn thất."}, **extra}


def answer_payload(*statements):
    return {"statements": list(statements), "caveats": [], "confidence": .8, "insufficient_context": False,
            "needs_clarification": False, "missing_field": None, "clarification": None,
            "case_assessments": [resolved_case()]}


def test_v19_statement_with_valid_application_is_accepted():
    bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(statement()))


@pytest.mark.parametrize(("changes", "message"), [
    ({"unit_id": "U9"}, "unit_id"),
    ({"application": {"label": "C1", "quote_index": 1, "case_quote": "hàng nhập khẩu",
                      "reasoning": "Suy luận."}}, "case_quote"),
    ({"application": {"label": "C1", "quote_index": 2, "case_quote": "Thực phẩm hết hạn phải tiêu hủy",
                      "reasoning": "Suy luận."}}, "evidence"),
    ({"application": {"label": "C1", "quote_index": 1, "case_quote": "Thực phẩm hết hạn phải tiêu hủy",
                      "reasoning": "Được trừ 30% giá trị."}}, "number"),
])
def test_v19_rejects_bad_unit_or_application(changes, message):
    with pytest.raises(ValidationError, match=message):
        bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(statement(**changes)))


def test_v19_requires_unit_id_when_units_exist():
    body = statement()
    body.pop("unit_id")
    with pytest.raises(ValidationError):
        bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(body))


def test_claim_units_survive_render_and_pruning():
    result = bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(
        statement(), statement(text="Doanh nghiệp được khấu trừ thuế GTGT đầu vào của hàng tổn thất này.",
                               application=None)))
    answer = render_statement_answer(result, CHUNKS)
    assert answer["evidence_bindings"]["claim_units"] == ["U1", "U1"]
    assert answer["evidence_bindings"]["claim_applications"][1] is None
    kept = retain_statement_evidence(answer, [2], [])
    assert kept["evidence_bindings"]["claim_units"] == ["U1"]
    assert kept["evidence_bindings"]["claim_applications"] == [None]


def test_v19_reasoning_may_repeat_a_number_from_the_rule_sentence():
    app = {"label": "C1", "quote_index": 2, "case_quote": "Thực phẩm hết hạn phải tiêu hủy",
           "reasoning": "Thuế suất 10% áp dụng cho hàng này."}
    body = statement(application=app, evidence=[{"label": "C1", "quote_index": 2}])
    bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(body))


def test_v19_schema_is_valid_on_the_strict_wire():
    schema = response_format_for(bound_case_answer(part_state(), per_part=True))["json_schema"]["schema"]
    assert_strict_objects(schema)


BRANCH = "Sản phẩm chưa chế biến hoặc chỉ qua sơ chế thông thường áp dụng thuế suất 5%."


def rendered(claims, units, cited):
    """A rendered v19 answer: one citation per claim, claim i cites citations[i-1]."""
    return {"answer": "\n\n".join(c + " [C1]" for c in claims),
            "citations": [{"label": "C1", "quote": q} for q in cited],
            "evidence_bindings": {"claims": [[i] for i in range(1, len(claims) + 1)], "caveats": [],
                                  "claim_units": units, "claim_applications": [None] * len(claims)}}


def check(unit, status, unknown=None):
    conditions = [{"field": unknown[0], "state": "unknown", "label": "C1", "quote": unknown[1], "facts": [],
                   "reason": "Chưa biết."}] if unknown else []
    return {"unit_id": unit, "status": status, "rule_evidence": [], "conditions": conditions, "reason": "x x"}


def test_unit_outcomes_map_each_status():
    checks = [check("U1", "resolved"), check("U2", "source_missing"), check("U3", "missing_facts", ("x", BRANCH))]
    assert unit_outcomes(checks) == {"U1": "answered", "U2": "no_source", "U3": "asks"}


def test_claim_citing_the_unknown_branch_sentence_is_dropped():
    answer = rendered(["Trà xanh chịu thuế suất 5%.", "Thuế GTGT tính trên giá bán."], ["U1", "U1"], [BRANCH, OTHER])
    reasons = violating_claims(answer, [check("U1", "missing_facts", ("product_form", BRANCH))])
    assert reasons == {1: "selects_unknown_branch"}


def test_amount_is_dropped_when_a_value_fact_is_unknown_but_a_rate_is_kept():
    answer = rendered(["Thuế suất là 15%.", "Số thuế phải nộp là 75.000.000 đồng."], ["U1", "U1"], [OTHER, OTHER])
    reasons = violating_claims(answer, [check("U1", "missing_facts", ("taxable_income", LOSS))])
    assert reasons == {2: "amount_with_unknown_value"}


def test_claims_of_a_source_missing_unit_are_kept_for_the_checker_as_a_partial_part():
    # Live 30/10 a unit marked source_missing over one unsourced side point still carried sourced claims.
    answer = rendered(["Phải lập hóa đơn.", "Chi phí được trừ."], ["U1", "U2"], [OTHER, OTHER])
    checks = [check("U1", "resolved"), check("U2", "source_missing"), check("U3", "source_missing")]
    assert violating_claims(answer, checks) == {}
    assert unit_outcomes(checks, ["U1", "U2"]) == {"U1": "answered", "U2": "partial", "U3": "no_source"}
    # A caveat of a unit with no claim at all still has no source.
    answer["caveats"] = ["Cần lưu hồ sơ. [C1]"]
    answer["evidence_bindings"].update(caveats=[[1]], caveat_units=["U3"])
    assert violating_claims(answer, checks, surface="caveats") == {1: "unit_source_missing"}


def test_legacy_answer_without_claim_units_is_untouched():
    answer = rendered(["Phải lập hóa đơn."], ["U1"], [OTHER])
    del answer["evidence_bindings"]["claim_units"]
    assert violating_claims(answer, [check("U1", "source_missing")]) == {}


def test_no_source_caveat_names_the_users_request():
    units = [{"unit_id": "U1", "request_quote": "hóa đơn thế nào"},
             {"unit_id": "U2", "request_quote": "chi phí TNDN ra sao"}]
    answer = rendered(["Phải lập hóa đơn."], ["U1"], [OTHER])
    caveats = no_source_caveats(answer, [check("U1", "resolved"), check("U2", "source_missing")], units)
    assert caveats == ["Chưa đủ căn cứ trong kho để trả lời phần \"chi phí TNDN ra sao\"."]


def test_misaligned_claim_units_drop_every_claim():
    # A zip over claims and units that disagree in length could keep a claim that picks the unknown branch.
    answer = rendered(["Thuế suất là 15%.", "Thuế GTGT tính trên giá bán."], ["U1", "U1"], [OTHER, OTHER])
    answer["evidence_bindings"]["claim_units"] = ["U1"]
    assert violating_claims(answer, [check("U1", "resolved")]) == {1: "claim_alignment_unknown"}



def test_amount_restating_a_known_figure_is_kept_but_a_computed_one_is_dropped():
    threshold = "Doanh nghiệp có doanh thu không quá 3 tỷ đồng áp dụng thuế suất 15%."
    answer = rendered(["Doanh thu 2,5 tỷ đồng không quá 3 tỷ đồng nên thuế suất là 15%.",
                       "Thuế phải nộp là 375 triệu đồng."], ["U1", "U1"], [threshold, threshold])
    checks = [check("U1", "missing_facts", ("taxable_income", LOSS))]
    assert violating_claims(answer, checks, known_text="Doanh thu năm 2025 là 2,5 tỷ đồng.") == {
        2: "amount_with_unknown_value"}
    assert violating_claims(answer, checks) == {1: "amount_with_unknown_value", 2: "amount_with_unknown_value"}

RATE15 = "Doanh nghiệp có tổng doanh thu năm trước liền kề không quá 3 tỷ đồng áp dụng thuế suất 15%."
FORMULA = "Thuế thu nhập doanh nghiệp phải nộp bằng thu nhập tính thuế nhân với thuế suất."
CIT = [{"label": "C1", "chunk_id": "c1", "document_number": "67/2025/QH15", "structure_path": "Điều 10",
        "document_title": "Luật Thuế thu nhập doanh nghiệp",
        "content": RATE15 + " " + FORMULA, "quote_choices": [RATE15, FORMULA]}]


def cit_state():
    question = "Doanh thu năm 2025 là 2,5 tỷ đồng. Ước tính thuế TNDN năm 2026 phải nộp bao nhiêu?"
    return {"question": question, "current_turn_id": "u1", "context_chunks": CIT, "retry_count": 0,
            "request_units": [{"unit_id": "U1", "request_quote": "thuế TNDN năm 2026 phải nộp bao nhiêu",
                               "application_intent": "apply_to_case"}], "on_date": date(2026, 10, 26)}


def cit_raw():
    return {"case_assessments": [{"unit_id": "U1", "status": "missing_facts",
                "rule_evidence": [{"label": "C1", "quote_index": 1}],
                "conditions": [{"label": "C1", "quote_index": 2, "field": "taxable_income", "state": "unknown",
                                "facts": [], "reason": "Chưa biết thu nhập tính thuế."}],
                "reason": "Thiếu thu nhập tính thuế."}],
            "insufficient_context": False, "needs_clarification": True, "missing_field": "taxable_income",
            "clarification": {"question": "Thu nhập tính thuế năm 2026 của công ty là bao nhiêu?",
                              "asked_about_quote": "thuế TNDN năm 2026", "options": []},
            "statements": [
                {"text": "Doanh thu năm trước 2,5 tỷ đồng không quá 3 tỷ đồng nên thuế suất là 15%.",
                 "evidence": [{"label": "C1", "quote_index": 1}], "unit_id": "U1", "application": None},
                {"text": "Số thuế phải nộp là 75.000.000 đồng.",
                 "evidence": [{"label": "C1", "quote_index": 1}], "unit_id": "U1", "application": None}],
            "caveats": [], "confidence": .6}


async def generated(raw, state, *, answer="v19", support="v18"):
    d = deps(base_gateway(answer=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer=answer, support=support)
    out = (await generation_nodes(d, None)["generate_with_citation"](state))["answer"]
    return out, d.gateway.calls[-1]["system"]


async def test_v19_keeps_what_is_known_and_asks_for_the_missing_value():
    answer, _ = await generated(cit_raw(), cit_state())
    assert not answer["needs_clarification"] and answer["pending_field"] == "taxable_income"
    assert "15%" in answer["answer"] and "75.000.000" not in answer["answer"]
    assert answer["dropped_claims"] == {2: "amount_with_unknown_value"}
    assert answer["clarification_view"]["question"].startswith("Thu nhập tính thuế")
    assert answer["case_assessments"][0]["status"] == "missing_facts"


async def test_v19_asks_like_v18_when_nothing_is_left_to_say():
    raw = cit_raw()
    raw["statements"] = raw["statements"][1:]
    answer, _ = await generated(raw, cit_state())
    assert answer["needs_clarification"] and not answer["answer"].strip()
    assert answer["dropped_claims"] == {1: "amount_with_unknown_value"}
    assert answer["clarification_view"] is not None


async def test_v19_one_source_missing_unit_does_not_force_insufficient_context():
    raw = cit_raw()
    raw["case_assessments"] = [
        {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote_index": 2}],
         "conditions": [], "reason": "Công thức có nguồn."},
        {"unit_id": "U2", "status": "source_missing", "rule_evidence": [], "conditions": [],
         "reason": "Không có nguồn."}]
    raw.update(needs_clarification=False, missing_field=None, clarification=None)
    raw["statements"] = [{"text": "Thuế phải nộp bằng thu nhập tính thuế nhân thuế suất.",
                          "evidence": [{"label": "C1", "quote_index": 2}], "unit_id": "U1", "application": None}]
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "hồ sơ gì", "application_intent": "general_rule"})
    answer, _ = await generated(raw, state)
    assert not answer["insufficient_context"] and answer["answer"]
    assert answer["dropped_claims"] == {}


async def test_v18_still_clears_statements_when_asking():
    raw = cit_raw()
    for s in raw["statements"]:
        s.pop("unit_id"), s.pop("application")
    answer, _ = await generated(raw, cit_state(), answer="v18", support="v17")
    assert answer["needs_clarification"] and not answer["answer"]
    assert "dropped_claims" not in answer


def test_v19_one_source_missing_unit_is_valid_but_all_missing_is_not():
    two = part_state()
    two["request_units"].append({"unit_id": "U2", "request_quote": "hồ sơ gì", "application_intent": "general_rule"})
    missing = {"unit_id": "U2", "status": "source_missing", "rule_evidence": [], "conditions": [],
               "reason": "Không có nguồn."}
    payload = {**answer_payload(statement()), "case_assessments": [resolved_case(), missing]}
    bound_case_answer(two, per_part=True).model_validate(payload)
    with pytest.raises(ValidationError, match="source_missing"):
        bound_case_answer(two, clarify=True).model_validate(payload)
    alone = {**answer_payload(statement()), "case_assessments": [{**missing, "unit_id": "U1"}]}
    bound_case_answer(part_state(), per_part=True).model_validate(alone)  # partial: its sourced statement stays
    with pytest.raises(ValidationError, match="lacks a source|sourced statement"):  # nothing sourced: refuse
        bound_case_answer(part_state(), per_part=True).model_validate({**alone, "statements": []})


def test_v19_derived_question_keeps_the_statements():
    raw = cit_raw()
    raw.update(needs_clarification=False, missing_field=None, clarification=None)
    result = bound_case_answer(cit_state(), per_part=True).model_validate(raw)
    assert result.needs_clarification and result.missing_field == "taxable_income"
    assert len(result.statements) == 2


def test_per_part_instructions_replace_the_concept_ban_with_checked_subsumption():
    assert "chứng minh khái niệm khác" in CASE_INSTRUCTIONS
    assert "chứng minh khái niệm khác" not in PER_PART_CASE_INSTRUCTIONS
    assert "không đồng nhất các khái niệm pháp lý khác nhau." in PER_PART_CASE_INSTRUCTIONS
    assert "có đủ mọi dấu hiệu" in PER_PART_CASE_INSTRUCTIONS
    assert "statements=[] và caveats=[]" not in PER_PART_CASE_INSTRUCTIONS


async def test_v19_prompt_states_known_parts_and_v18_prompt_is_unchanged():
    _, system = await generated(cit_raw(), cit_state())
    assert PER_PART_ANSWER_STYLE in system and "có đủ mọi dấu hiệu" in system
    assert "luôn hỏi lại" not in system and "statements=[] và caveats=[]; backend" not in system
    assert "kỳ khác kỳ đang tính" in PER_PART_ANSWER_STYLE
    raw = cit_raw()
    for s in raw["statements"]:
        s.pop("unit_id"), s.pop("application")
    _, system = await generated(raw, cit_state(), answer="v18", support="v17")
    assert CASE_ANSWER_STYLE in system and PER_PART_ANSWER_STYLE not in system
    assert "chứng minh khái niệm khác" in system


def caveat(text, quote_index=1, unit="U1"):
    return {"text": text, "evidence": [{"label": "C1", "quote_index": quote_index}], "unit_id": unit,
            "application": None}


async def test_v19_caveat_with_a_computed_amount_is_dropped():
    raw = cit_raw()
    raw["caveats"] = [caveat("Thuế phải nộp ước tính là 75.000.000 đồng."),
                      caveat("Thuế suất có thể thay đổi theo ưu đãi.")]
    answer, _ = await generated(raw, cit_state())
    assert answer["caveats"] == ["Thuế suất có thể thay đổi theo ưu đãi. [C1]"]
    assert answer["dropped_caveats"] == {1: "amount_with_unknown_value"}
    assert answer["evidence_bindings"]["caveat_units"] == ["U1"]
    assert all("75.000.000" not in c for c in answer["caveats"])


async def test_v19_caveat_citing_the_unknown_branch_sentence_is_dropped():
    raw = cit_raw()
    raw["caveats"] = [caveat("Cần đối chiếu cách xác định thuế phải nộp.", quote_index=2)]
    answer, _ = await generated(raw, cit_state())
    assert answer["caveats"] == [] and answer["dropped_caveats"] == {1: "selects_unknown_branch"}


async def test_v19_caveat_of_a_source_missing_unit_is_dropped():
    raw = cit_raw()
    raw["case_assessments"] = [
        {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote_index": 2}],
         "conditions": [], "reason": "Công thức có nguồn."},
        {"unit_id": "U2", "status": "source_missing", "rule_evidence": [], "conditions": [],
         "reason": "Không có nguồn."}]
    raw.update(needs_clarification=False, missing_field=None, clarification=None)
    raw["statements"] = [{"text": "Thuế phải nộp bằng thu nhập tính thuế nhân thuế suất.",
                          "evidence": [{"label": "C1", "quote_index": 2}], "unit_id": "U1", "application": None}]
    raw["caveats"] = [caveat("Hồ sơ gồm tờ khai quyết toán.", unit="U2")]
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "hồ sơ gì", "application_intent": "general_rule"})
    answer, _ = await generated(raw, state)
    assert answer["caveats"] == [] and answer["dropped_caveats"] == {1: "unit_source_missing"}


def test_misaligned_caveat_units_drop_every_caveat():
    answer = rendered(["Phải lập hóa đơn."], ["U1"], [OTHER])
    answer["caveats"] = ["Lưu ý một. [C1]", "Lưu ý hai. [C1]"]
    answer["evidence_bindings"].update(caveats=[[1], [1]], caveat_units=["U1"])
    assert violating_claims(answer, [check("U1", "resolved")], surface="caveats") == {
        1: "claim_alignment_unknown"}


async def test_v19_everything_dropped_without_asking_is_insufficient_context():
    raw = cit_raw()
    raw["case_assessments"] = [{"unit_id": "U1", "status": "source_missing", "rule_evidence": [],
                                "conditions": [], "reason": "Không có nguồn."}]
    raw.update(needs_clarification=False, missing_field=None, clarification=None, insufficient_context=True)
    answer, _ = await generated(raw, cit_state())
    assert answer["insufficient_context"]
    # A source_missing unit next to an answered one, whose only claim belongs to the source_missing unit.
    raw = cit_raw()
    raw["case_assessments"] = [
        {"unit_id": "U1", "status": "source_missing", "rule_evidence": [], "conditions": [], "reason": "Không có."},
        {"unit_id": "U2", "status": "resolved", "rule_evidence": [{"label": "C1", "quote_index": 2}],
         "conditions": [], "reason": "Công thức có nguồn."}]
    raw.update(needs_clarification=False, missing_field=None, clarification=None)
    raw["statements"] = raw["statements"][:1]
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "công thức", "application_intent": "general_rule"})
    answer, _ = await generated(raw, state)
    # The source_missing unit kept its own sourced claim: a partial part, not a refusal.
    assert answer["dropped_claims"] == {} and answer["answer"].strip()
    assert not answer["insufficient_context"] and not answer["needs_clarification"]


def verdicts(**flags):
    return {"claim_evidence": [{"item_id": 1, "supported": True, "citation_indices": [1], "reason": "", **flags}],
            "caveat_evidence": [], "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": []}


@pytest.mark.parametrize("part_flags", [{"depends_on_unknown": True, "application_valid": None},
                                        {"depends_on_unknown": False, "application_valid": False}])
def test_flagged_claim_counts_as_unsupported(part_flags):
    schema = unit_support_schema(((1,),), (), ("C1",), part_flags=True)
    assert schema.model_validate(verdicts(**part_flags)).unsupported_claims == [1]


def test_unflagged_claim_stays_supported():
    schema = unit_support_schema(((1,),), (), ("C1",), part_flags=True)
    assert schema.model_validate(verdicts(depends_on_unknown=False, application_valid=None)).unsupported_claims == []


def schema_size(schema):
    """Properties and object-nesting depth of what a provider compiles: $ref expanded per use, orphan $defs ignored.

    The keyed-list transform leaves the original item def in $defs unreferenced; counting it would
    charge the schema for something no provider compiles."""
    wire = response_format_for(schema)["json_schema"]["schema"]
    defs = wire.get("$defs", {})

    def walk(node, depth=0):
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(defs[node["$ref"].rsplit("/", 1)[1]], depth)
            props = len(node.get("properties", {}))
            # Depth counts object levels only: a nullable bool adds an anyOf, not a nested structure.
            below = depth + (1 if props else 0)
            children = [walk(v, below) for k, v in node.items() if k != "$defs"]
            return props + sum(c[0] for c in children), max([below, *(c[1] for c in children)])
        if isinstance(node, list):
            children = [walk(v, depth) for v in node]
            return sum(c[0] for c in children), max([depth, *(c[1] for c in children)])
        return 0, depth
    return walk(wire)


def test_part_flags_keep_the_checker_schema_small():
    # Anthropic rejected the v17 checker schema as "compiled grammar is too large" (30/10): new checks are flat
    # booleans on the existing verdict, never new nested structures.
    before = schema_size(unit_support_schema(((1,), (2,)), ((1,),), ("C1", "C2")))
    after = schema_size(unit_support_schema(((1,), (2,)), ((1,),), ("C1", "C2"), part_flags=True))
    assert after[0] - before[0] <= 4 and after[1] == before[1]


def test_composed_v18_checker_schema_validates_a_minimal_verdict():
    from app.modules.tax_qa.workflows.case_resolution import with_case_checks
    from app.modules.tax_qa.workflows.request_coverage import coverage_schema
    from tests.unit.test_case_resolution import state as case_state
    from tests.unit.test_case_resolution import verdict as case_verdict

    s = case_state()
    base = unit_support_schema(((1,), (2,)), ((3, 4, 1),), tuple(c["label"] for c in s["context_chunks"]),
                               part_flags=True)
    covered = coverage_schema(base, s["question"], s["context_chunks"], 2, (), (("U1", s["question"]),))
    composed = with_case_checks(covered, s, clarify=True)
    assert composed.keyed_lists == base.keyed_lists
    payload = case_verdict(s)
    payload["claim_evidence"][0].update(depends_on_unknown=True, application_valid=None)
    payload["claim_evidence"][1].update(depends_on_unknown=False, application_valid=True)
    result = composed.model_validate(payload)
    assert result.unsupported_claims == [1]
    assert [v["supported"] for v in result.to_workflow_result().claim_evidence] == [False, True]


async def checker_call(support, applications):
    from tests.unit.test_case_resolution import state as case_state
    from tests.unit.test_case_resolution import verdict as case_verdict

    s = case_state()
    if applications is not None:
        s["answer"]["evidence_bindings"]["claim_applications"] = applications
    gateway = base_gateway(verify=case_verdict(s))
    d = deps(gateway, None)
    d.prompts = PromptVersions(rewrite="v18", answer="v16", support=support)
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    await verification_nodes(d, None)["verify_support"](s)
    return next(c for c in gateway.calls if c["task"] == "verify")


async def test_checker_prompt_defines_the_flags_only_for_v18():
    assert "depends_on_unknown" in (await checker_call("v18", None))["system"]
    assert "depends_on_unknown" not in (await checker_call("v17", None))["system"]


async def test_checker_cards_carry_the_claim_application_for_v18():
    marker = "ÁP DỤNG-THỬ-1"
    v18 = await checker_call("v18", [marker, "ÁP DỤNG-THỬ-2"])
    assert marker in v18["user"] and "ÁP DỤNG-THỬ-2" in v18["user"]
    assert marker not in (await checker_call("v17", [marker, "x"]))["user"]
    assert marker not in (await checker_call("v18", None))["user"]  # key absent: no crash


from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes  # noqa: E402


def per_part_deps():
    d = deps(base_gateway(), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return d


def composed_answer(**extra):
    return {"answer": "Thuế suất là 15%. [C1]", "citations": [{"label": "C1", "quote": RATE15}],
            "caveats": [], "confidence": .8, "insufficient_context": False, "needs_clarification": False,
            "evidence_bindings": {"claims": [[1]], "caveats": [], "claim_units": ["U1"],
                                  "claim_applications": [None]}, **extra}


async def test_answered_part_is_shown_with_the_question_for_the_missing_fact():
    state = {**cit_state(), "trace_id": "t", "answer": composed_answer(
        pending_field="taxable_income",
        clarification_view={"field": "taxable_income", "question": "Thu nhập tính thuế năm 2026 là bao nhiêu?",
                            "why": None, "options": []},
        case_assessments=[check("U1", "missing_facts", ("taxable_income", FORMULA))])}
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert out["status"] == "answered" and "15%" in out["answer"]
    assert out["clarification"].startswith("Thu nhập tính thuế") and out["clarification_field"] == "taxable_income"


async def test_no_source_part_becomes_a_caveat_not_a_refusal():
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "chi phí TNDN ra sao",
                                   "application_intent": "general_rule"})
    state.update(trace_id="t", answer=composed_answer(case_assessments=[check("U1", "resolved"),
                                                                       check("U2", "source_missing")]))
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert out["status"] == "answered"
    assert "Chưa đủ căn cứ trong kho để trả lời phần \"chi phí TNDN ra sao\"." in out["caveats"]


async def test_single_resolved_unit_gets_no_extra_caveat():
    state = {**cit_state(), "trace_id": "t", "answer": composed_answer(case_assessments=[check("U1", "resolved")])}
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert not [c for c in out["caveats"] if c.startswith("Chưa đủ căn cứ")]


def test_answered_turn_with_a_question_keeps_the_pending_field():
    from app.modules.tax_qa.domain.task_context import task_for_turn
    result = {"status": "answered", "clarification": "Thu nhập tính thuế là bao nhiêu?",
              "clarification_field": "taxable_income"}
    assert task_for_turn("u1", [], {}, result)["pending_field"] == "taxable_income"


async def test_every_unit_without_source_still_refuses_and_repairs_retrieval():
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    state = cit_state()
    state["answer"] = {**composed_answer(), "case_assessments": [check("U1", "source_missing")]}
    raw = {"claim_evidence": {"claim_1": {"supported": True, "citation_indices": [1], "reason": "",
                                          "depends_on_unknown": False, "application_valid": None}},
           "caveat_evidence": {}, "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": [],
           "case_checks": [{"unit_id": "U1", "status": "source_missing", "rule_evidence": [], "conditions": [],
                            "reason": "Không có nguồn."}], "clarification": None}
    # No request_checks: cit_state() has no conversation_resolution, so the v18 wire has no coverage field.
    d = deps(base_gateway(verify=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    update = await verification_nodes(d, None)["verify_support"](state)
    # The checker backs the claim, so the source_missing unit is partial and its claim is kept.
    assert not update.get("retrieval_repair_units") and "15%" in update["answer"]["answer"]
    raw["claim_evidence"]["claim_1"].update(supported=False, reason="Nguồn không nói.", citation_indices=[])
    update = await verification_nodes(d, None)["verify_support"](
        {**state, "answer": {**state["answer"]}})
    assert update.get("retrieval_repair_units") == ["U1"] or update["answer"]["insufficient_context"]


def checker_raw(case_checks, claims=1, caveats=0):
    """A v18 checker wire that backs every claim and caveat; the case view alone decides what is dropped."""
    verdict = {"supported": True, "reason": "", "depends_on_unknown": False, "application_valid": None}
    return {"claim_evidence": {f"claim_{n}": {**verdict, "citation_indices": [n]} for n in range(1, claims + 1)},
            "caveat_evidence": {f"caveat_{n}": {"supported": True, "reason": "", "citation_indices": [claims]}
                                for n in range(1, caveats + 1)},
            "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": [],
            "case_checks": case_checks, "clarification": None}


ASKS_U1 = {"unit_id": "U1", "status": "missing_facts", "rule_evidence": [{"label": "C1", "quote_index": 1}],
           "conditions": [{"label": "C1", "quote_index": 2, "field": "taxable_income", "state": "unknown",
                           "facts": [], "reason": "Chưa biết thu nhập tính thuế."}],
           "reason": "Thiếu thu nhập tính thuế."}
RESOLVED_U1 = {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote_index": 1}],
               "conditions": [], "reason": "Thuế suất có nguồn."}
MISSING_U2 = {"unit_id": "U2", "status": "source_missing", "rule_evidence": [], "conditions": [],
              "reason": "Không có nguồn."}


async def run_verification(node, state, raw):
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    d = deps(base_gateway(verify=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return await verification_nodes(d, None)[node](state)


def two_unit_state():
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "chi phí TNDN ra sao",
                                   "application_intent": "general_rule"})
    state["answer"] = {
        "answer": "Thuế suất là 15%. [C1]\n\nChi phí được trừ khi có hóa đơn. [C1]",
        "citations": [{"label": "C1", "quote": RATE15}, {"label": "C1", "quote": FORMULA}],
        "caveats": ["Cần lưu giữ hóa đơn chi phí. [C1]"], "confidence": .8, "insufficient_context": False,
        "needs_clarification": False,
        "evidence_bindings": {"claims": [[1], [2]], "caveats": [[2]], "claim_units": ["U1", "U2"],
                              "claim_applications": [None, None], "caveat_units": ["U2"]},
        "case_assessments": [check("U1", "resolved"), check("U2", "resolved")]}
    return state


async def test_checker_missing_fact_keeps_the_answered_claim_and_carries_the_question():
    state = {**cit_state(), "answer": composed_answer(case_assessments=[check("U1", "resolved")])}
    update = await run_verification("verify_support", state, checker_raw([ASKS_U1]))
    assert not update.get("validation_error")
    answer = update["answer"]
    assert not answer["needs_clarification"] and "15%" in answer["answer"]
    assert answer["pending_field"] == "taxable_income"
    assert answer["case_checks"][0]["status"] == "missing_facts"


async def test_checker_source_missing_part_with_a_backed_claim_is_kept_as_partial():
    update = await run_verification("verify_support", two_unit_state(),
                                    checker_raw([RESOLVED_U1, MISSING_U2], claims=2, caveats=1))
    assert not update.get("validation_error") and not update.get("failed_claims")
    answer = update["answer"]
    assert answer["evidence_bindings"]["claim_units"] == ["U1", "U2"] and len(answer["caveats"]) == 1
    assert not answer.get("insufficient_context") and not update["citation_check"].get("per_part_dropped_claims")


async def test_final_check_keeps_a_partial_part_and_the_rest():
    update = await run_verification("verify_kept", two_unit_state(),
                                    checker_raw([RESOLVED_U1, MISSING_U2], claims=2, caveats=1))
    answer = update["answer"]
    assert not answer.get("insufficient_context") and not answer.get("needs_clarification")
    assert answer["answer"].split("\n\n") == ["Thuế suất là 15%. [C1]", "Chi phí được trừ khi có hóa đơn. [C1]"]


async def test_a_partial_part_gets_the_code_made_incomplete_source_caveat():
    state = two_unit_state()
    state.update(trace_id="t", answer={**state["answer"], "case_checks": [RESOLVED_U1, MISSING_U2]})
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert "Nguồn trong kho chưa đủ để trả lời đầy đủ phần \"chi phí TNDN ra sao\"." in out["caveats"]
    assert not [c for c in out["caveats"] if c.startswith("Chưa đủ căn cứ trong kho")]


async def test_other_asking_parts_are_told_they_will_be_asked_later():
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "chi phí TNDN ra sao",
                                   "application_intent": "general_rule"})
    state.update(trace_id="t", answer=composed_answer(
        pending_field="taxable_income",
        case_checks=[check("U1", "missing_facts", ("taxable_income", FORMULA)),
                     check("U2", "missing_facts", ("business_type", FORMULA))]))
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert out["status"] == "answered" and out["clarification_field"] == "taxable_income"
    assert "Phần \"chi phí TNDN ra sao\" cần thêm thông tin; em sẽ hỏi tiếp sau." in out["caveats"]
    assert not [c for c in out["caveats"] if "thuế TNDN năm 2026 phải nộp" in c]


async def test_checker_dropped_caveat_keeps_the_units_of_the_caveats_left():
    state = two_unit_state()
    state["answer"]["caveats"] = ["Cần lưu giữ hóa đơn chi phí. [C1]", "Thuế suất có thể đổi theo ưu đãi. [C1]"]
    state["answer"]["evidence_bindings"].update(caveats=[[2], [1]], caveat_units=["U2", "U1"])
    raw = checker_raw([RESOLVED_U1, {**RESOLVED_U1, "unit_id": "U2"}], claims=2, caveats=2)
    raw["caveat_evidence"]["caveat_1"].update(supported=False, reason="Nguồn không nói về lưu giữ hóa đơn.",
                                              citation_indices=[])
    raw["caveat_evidence"]["caveat_2"]["citation_indices"] = [1]
    answer = (await run_verification("verify_support", state, raw))["answer"]
    assert answer["caveats"] == ["Thuế suất có thể đổi theo ưu đãi. [C1]"]
    assert answer["evidence_bindings"]["caveat_units"] == ["U1"]


async def test_unresolved_condition_of_one_claim_does_not_fail_the_answered_parts():
    raw = checker_raw([RESOLVED_U1, {**RESOLVED_U1, "unit_id": "U2"}], claims=2, caveats=1)
    raw["unresolved_conditions"] = [{"claim_id": 2, "label": "C1", "quote": FORMULA,
                                     "missing_field": "taxable_income",
                                     "branches": ["Có thu nhập tính thuế", "Không có thu nhập tính thuế"]}]
    update = await run_verification("verify_support", two_unit_state(), raw)
    assert not update.get("conditional_retry_pending") and update["failed_claims"] == [2]


async def test_checker_unknown_field_wins_over_the_generators_question():
    state = {**cit_state(), "answer": composed_answer(
        case_assessments=[check("U1", "resolved")], pending_field="business_type",
        clarification_view={"field": "business_type", "question": "Doanh nghiệp thuộc loại hình nào?",
                            "why": None, "options": []})}
    answer = (await run_verification("verify_support", state, checker_raw([ASKS_U1])))["answer"]
    assert answer["pending_field"] == "taxable_income"
    assert answer["clarification_view"] is None or answer["clarification_view"]["field"] == "taxable_income"


async def test_only_the_asked_part_is_spared_the_ask_later_caveat():
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "chi phí TNDN ra sao",
                                   "application_intent": "general_rule"})
    state.update(trace_id="t", answer=composed_answer(
        pending_field="business_type",
        case_checks=[check("U1", "missing_facts", ("taxable_income", FORMULA)),
                     check("U2", "missing_facts", ("business_type", FORMULA))]))
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert out["clarification_field"] == "business_type"
    assert "Phần \"thuế TNDN năm 2026 phải nộp bao nhiêu\" cần thêm thông tin; em sẽ hỏi tiếp sau." in out["caveats"]
    assert not [c for c in out["caveats"] if "chi phí TNDN ra sao" in c]


async def test_every_claim_pruned_beside_an_asking_part_asks_instead_of_refusing():
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    state = {**cit_state(), "trace_id": "t", "failed_claims": [1], "answer": composed_answer(
        pending_field="taxable_income", case_checks=[check("U1", "missing_facts", ("taxable_income", FORMULA))])}
    out = (await verification_nodes(per_part_deps(), None)["low_confidence"](state))["answer"]
    assert out["needs_clarification"] and out["missing_field"] == "taxable_income" and not out["answer"]
    assert not out.get("insufficient_context")
    # A composed answer that reaches the end with no claim left is asked, not refused.
    state["answer"] = composed_answer(answer="", pending_field="taxable_income",
                                      case_checks=[check("U1", "missing_facts", ("taxable_income", FORMULA))])
    response = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert response["status"] == "needs_clarification" and response["clarification_field"] == "taxable_income"


def planted_errors():
    import json
    from pathlib import Path
    return json.loads((Path(__file__).parents[1] / "eval/checker_planted_errors.v1.json").read_text(encoding="utf-8"))


def test_planted_error_set_is_well_formed():
    data = planted_errors()
    kinds = {"wrong_rate", "unknown_branch", "wrong_subject", "unsupported_citation"}
    assert len(data["items"]) >= 20 and {i["error_type"] for i in data["items"]} == kinds
    for kind in kinds:
        assert sum(i["error_type"] == kind for i in data["items"]) >= 5
    assert len({i["id"] for i in data["items"]}) == len(data["items"])
    for item in data["items"]:
        assert item["chunk_ids"] and item["expected"]["must_fail"] is True
        assert 1 <= item["expected"]["claim_id"] <= len(item["answer"]["statements"])


def test_planted_statements_are_single_claims_on_known_labels_and_units():
    from app.modules.tax_qa.domain.citations import split_claims
    for item in planted_errors()["items"]:
        labels = {f"C{n}" for n in range(1, len(item["chunk_ids"]) + 1)}
        units = {u["unit_id"] for u in item["request_units"]}
        for statement in item["answer"]["statements"]:
            assert len(split_claims(statement["text"])) == 1, item["id"]
            assert statement["unit_id"] in units and statement["evidence"], item["id"]
            assert {e["label"] for e in statement["evidence"]} <= labels and all(
                e["quote_index"] >= 1 for e in statement["evidence"]), item["id"]


def test_planted_questions_do_not_come_from_the_supermarket_set():
    import json
    from pathlib import Path

    def leaves(node):
        if isinstance(node, str):
            yield " ".join(node.casefold().split())
        elif isinstance(node, dict):
            for value in node.values():
                yield from leaves(value)
        elif isinstance(node, list):
            for value in node:
                yield from leaves(value)

    path = Path(__file__).parents[1] / "eval/supermarket_qa.v1.json"
    strings = set(leaves(json.loads(path.read_text(encoding="utf-8"))))
    assert len(strings) > 50  # the walk really reached the questions
    assert not [i["id"] for i in planted_errors()["items"]
                if " ".join(i["question"].casefold().split()) in strings]


async def test_v18_checker_gets_the_subsumption_wording_and_v17_is_unchanged():
    v18 = (await checker_call("v18", None))["system"]
    assert "chứng minh khái niệm khác" not in v18
    assert "không đồng nhất các khái niệm pháp lý khác nhau." in v18 and "có đủ mọi dấu hiệu" in v18
    assert "statements=[] và caveats=[]" not in v18
    assert PER_PART_ANSWER_STYLE not in v18 and CASE_ANSWER_STYLE not in v18
    v17 = (await checker_call("v17", None))["system"]
    assert "chứng minh khái niệm khác" in v17 and "có đủ mọi dấu hiệu" not in v17


def answered_with_question():
    task = {"root_turn_ids": ["t1"], "pending_request_turn_ids": ["t1"], "entity_refs": [],
            "pending_field": "taxable_income"}
    return {"turn_id": "t1", "question": "Thuế suất TNDN là bao nhiêu?", "status": "answered", "task": task}


def test_answered_turn_with_a_follow_up_question_stays_open():
    from app.modules.tax_qa.domain.conversation_memory import prompt_memory
    from app.modules.tax_qa.domain.task_context import open_requests

    request = answered_with_question()
    assert [e["waiting_for"] for e in open_requests([request])] == ["taxable_income"]
    closed = {**request, "task": {**request["task"], "pending_field": None}}
    assert open_requests([closed]) == []
    state = {"history": [{"role": "user", "content": request["question"], "message_id": "t1"},
                         {"role": "assistant", "content": "15%", "conversation_state": {"requests": [request]}}]}
    assert prompt_memory(state)["open_requests"][0]["waiting_for"] == "taxable_income"


def test_short_reply_after_an_answered_turn_with_a_question_continues_it():
    from app.modules.tax_qa.domain.query import focused_request, is_clarification_reply

    request = answered_with_question()
    state = {"question": "500 triệu", "history": [
        {"role": "user", "content": request["question"], "message_id": "t1"},
        {"role": "assistant", "content": "15%", "conversation_state": {"requests": [request]}}]}
    assert is_clarification_reply(state)
    assert focused_request(state)["clarification_field"] == "taxable_income"


def test_a_branch_stated_as_the_sources_condition_is_kept_but_not_once_applied_to_the_case():
    # Live 30/10 every rule of an asks part was dropped for citing the branch sentence, leaving only a question.
    claims = ["Nếu hàng tổn thất không được bồi thường thì được khấu trừ thuế GTGT đầu vào.",
              "Trường hợp hàng không thuộc trường hợp khác thì áp dụng thuế suất 10%.",
              "Hàng của siêu thị được khấu trừ thuế GTGT đầu vào."]
    answer = rendered(claims, ["U1", "U1", "U1"], [LOSS, OTHER, LOSS])
    checks = [check("U1", "missing_facts", ("transaction_type", LOSS))]
    assert violating_claims(answer, checks) == {3: "selects_unknown_branch"}
    answer["evidence_bindings"]["claim_applications"][0] = {"label": "C1", "quote_index": 1,
                                                            "case_quote": "tiêu hủy", "reasoning": "x"}
    assert violating_claims(answer, checks) == {1: "selects_unknown_branch", 3: "selects_unknown_branch"}


def test_v19_style_asks_for_each_branch_as_a_condition_before_the_question():
    assert '"Nếu" hoặc "Trường hợp"' in PER_PART_ANSWER_STYLE and "application=null" in PER_PART_ANSWER_STYLE


async def test_a_part_waiting_for_the_asked_fact_is_not_told_it_is_asked_later():
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "chi phí TNDN ra sao",
                                   "application_intent": "general_rule"})
    state.update(trace_id="t", answer=composed_answer(
        pending_field="taxable_income",
        case_checks=[check("U1", "missing_facts", ("taxable_income", FORMULA)),
                     check("U2", "missing_facts", ("taxable_income", FORMULA))]))
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert out["clarification_field"] == "taxable_income"
    assert not [c for c in out["caveats"] if "hỏi tiếp sau" in c]


async def test_coverage_caveat_names_only_parts_no_other_line_speaks_for():
    from app.modules.tax_qa.workflows.request_coverage import answer_fingerprint, coverage_report
    state = cit_state()
    state["request_units"] += [{"unit_id": "U2", "request_quote": "chi phí TNDN ra sao",
                                "application_intent": "general_rule"},
                               {"unit_id": "U3", "request_quote": "hồ sơ gồm gì", "application_intent": "general_rule"}]
    answer = composed_answer(pending_field="taxable_income", case_checks=[
        check("U1", "missing_facts", ("taxable_income", FORMULA)), check("U2", "source_missing"),
        check("U3", "resolved")])
    report = coverage_report([{"unit_id": u, "request_quote": q, "status": "unverified", "claim_ids": [],
                               "label": "", "quote": ""} for u, q in (
        ("U1", "thuế TNDN năm 2026 phải nộp bao nhiêu"), ("U2", "chi phí TNDN ra sao"), ("U3", "hồ sơ gồm gì"))])
    state.update(trace_id="t", answer=answer,
                 citation_check={**report, "request_coverage_answer_sha256": answer_fingerprint(answer)})
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert "Phần trả lời còn thiếu: hồ sơ gồm gì." in out["caveats"]
    assert "Chưa đủ căn cứ trong kho để trả lời phần \"chi phí TNDN ra sao\"." in out["caveats"]
    assert not [c for c in out["caveats"] if c.startswith("Phần trả lời còn thiếu") and "TNDN" in c]


def test_a_clause_after_the_semicolon_keeps_its_statements_condition():
    # Live 30/10 008: the clause after ";" in "Nếu ... thì ...; phải có hồ sơ chứng minh" was dropped as a branch.
    answer = rendered(["Nếu hàng tổn thất không được bồi thường thì được khấu trừ;",
                       "cơ sở kinh doanh phải có hồ sơ chứng minh tổn thất.",
                       "Hàng của siêu thị được khấu trừ."], ["U1", "U1", "U1"], [LOSS, LOSS, LOSS])
    answer["evidence_bindings"]["claim_items"] = [1, 1, 2]
    checks = [check("U1", "missing_facts", ("transaction_type", LOSS))]
    assert violating_claims(answer, checks) == {3: "selects_unknown_branch"}
