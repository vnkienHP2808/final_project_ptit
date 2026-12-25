"""A case-written clarification: the model words the question, code shows each option as its source sentence."""

import pytest

from app.modules.tax_qa.domain.clarification import QUESTIONS
from app.modules.tax_qa.domain.task_context import task_for_turn
from app.modules.tax_qa.workflows.case_resolution import (
    CLARIFICATION_WHY,
    CaseClarification,
    bound_case_answer,
    checked_clarification,
)
from app.modules.tax_qa.workflows.nodes.decision import written_clarification

RAW = "Sản phẩm trồng trọt chưa chế biến thành các sản phẩm khác hoặc chỉ qua sơ chế thông thường áp dụng thuế suất 5%."
MADE = "Sản phẩm đã chế biến thành sản phẩm khác áp dụng thuế suất 10%."
REDUCED = "Giảm 20% mức tỷ lệ % để tính thuế giá trị gia tăng đối với hàng hóa áp dụng thuế suất 10%."
CHUNKS = [{"label": "C1", "chunk_id": "k1", "document_number": "48/2024/QH15", "structure_path": "Điều 9",
           "content": RAW, "quote_choices": [RAW, MADE, REDUCED]}]
STATE = {"question": "Trà xanh bên anh bán trong nước thì thuế GTGT thế nào?", "current_turn_id": "u1",
         "context_chunks": CHUNKS, "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case"}]}


def clarification(**changes):
    value = {"question": "Trà xanh bên anh là lá trà chỉ sơ chế hay đã chế biến thành sản phẩm khác?",
             "asked_about_quote": "Trà xanh",
             "options": [{"choice": "Chỉ sơ chế", "label": "C1", "quote_index": 1},
                         {"choice": "Đã chế biến", "label": "C1", "quote_index": 2}]}
    return CaseClarification.model_validate({**value, **changes})


def test_written_question_keeps_the_model_question_and_source_sentences():
    view, reason = checked_clarification(clarification(), "product_form", STATE)
    assert reason is None and view["question"].startswith("Trà xanh bên anh")
    assert [o["quote"] for o in view["options"]] == [RAW, MADE]
    assert [o["rate"] for o in view["options"]] == ["5%", "10%"]
    assert view["why"] == CLARIFICATION_WHY  # never worded from the field name


@pytest.mark.parametrize(("changes", "reason"), [
    ({"question": "Trà xanh là sơ chế. Hay đã chế biến"}, "not_one_question"),
    ({"question": "Trà sơ chế hay chế biến? Bên anh bán ở đâu?"}, "not_one_question"),
    ({"asked_about_quote": "cà phê"}, "asked_about_quote_not_in_user_turns"),
    ({"question": "Trà xanh chịu 5% hay đã chế biến thành sản phẩm khác?"}, "question_adds_number"),
    ({"options": [{"choice": "Chỉ sơ chế", "label": "C9", "quote_index": 1},
                  {"choice": "Đã chế biến", "label": "C1", "quote_index": 2}]}, "option_source_invalid"),
    ({"options": [{"choice": "Chỉ sơ chế", "label": "C1", "quote_index": 7},
                  {"choice": "Đã chế biến", "label": "C1", "quote_index": 2}]}, "option_source_invalid"),
    ({"options": [{"choice": "Chỉ sơ chế", "label": "C1", "quote_index": 1},
                  {"choice": "chỉ  Sơ chế", "label": "C1", "quote_index": 2}]}, "options_not_distinct"),
])
def test_each_check_falls_back_to_the_template(changes, reason):
    assert checked_clarification(clarification(**changes), "product_form", STATE) == (None, reason)


def test_a_checked_question_with_one_option_is_kept_without_options():
    view, reason = checked_clarification(clarification(options=[
        {"choice": "Chỉ sơ chế", "label": "C1", "quote_index": 1}]), "product_form", STATE)
    assert reason == "fewer_than_two_options"
    assert view == {"field": "product_form", "question": clarification().question, "why": None, "options": []}


def test_missing_clarification_is_a_fallback():
    assert checked_clarification(None, "product_form", STATE) == (None, "missing")


def test_rate_is_shown_only_when_the_sentence_states_one_rate():
    view, _ = checked_clarification(clarification(options=[
        {"choice": "Chỉ sơ chế", "label": "C1", "quote_index": 1},
        {"choice": "Được giảm", "label": "C1", "quote_index": 3}]), "product_form", STATE)
    assert [o["rate"] for o in view["options"]] == ["5%", None]


def test_value_fields_ask_without_options():
    view, reason = checked_clarification(clarification(
        question="Thu nhập tính thuế của công ty bán trà xanh là bao nhiêu?", options=[]), "taxable_income", STATE)
    assert reason is None and view["options"] == [] and view["why"] is None


def test_rendered_lines_quote_the_source_and_cite_it():
    view, _ = checked_clarification(clarification(), "product_form", STATE)
    text, extra = written_clarification(view, CHUNKS)
    assert text.splitlines()[1] == f"- Chỉ sơ chế → 5%: \"{RAW}\" [C1]"
    assert [c["quote"] for c in extra["citations"]] == [RAW, MADE]
    assert extra["clarification_options"][1] == {"choice": "Đã chế biến", "rate": "10%", "label": "C1"}


def test_task_frame_keeps_the_choice_names():
    result = {"status": "needs_clarification", "clarification": "Trà xanh sơ chế hay chế biến?",
              "clarification_field": "product_form",
              "clarification_options": [{"choice": "Chỉ sơ chế"}, {"choice": "Đã chế biến"}]}
    assert task_for_turn("u2", [], {}, result)["pending_options"] == ["Chỉ sơ chế", "Đã chế biến"]


def test_v18_schema_carries_the_clarification_and_v17_does_not():
    assert "clarification" in bound_case_answer(STATE, clarify=True).model_fields
    assert "clarification" not in bound_case_answer(STATE).model_fields


async def test_v18_generation_and_decision_show_the_written_question_end_to_end():
    from app.infrastructure.llm.gateway import response_format_for
    from app.modules.tax_qa.application.ports import PromptVersions
    from app.modules.tax_qa.domain.citations import source_quote_blocks_v2
    from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes
    from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
    from tests.unit.test_case_resolution import raw_clarification
    from tests.unit.test_case_resolution import state as case_state
    from tests.unit.test_strict_answer_wire import assert_strict_objects
    from tests.unit.test_tax_qa_graph import base_gateway, deps

    s = case_state()
    for c in s["context_chunks"]:
        c["quote_choices"] = source_quote_blocks_v2(c["content"])
    choices = [(c["label"], i) for c in s["context_chunks"] for i, _ in enumerate(c["quote_choices"], 1)]
    assert len(choices) >= 2, "fixture needs two source sentences"
    raw = raw_clarification(s)
    product = s["question"].split()[0]
    raw["clarification"] = {"question": f"{product} bên anh/chị chỉ sơ chế hay đã chế biến thành sản phẩm khác?",
                            "asked_about_quote": product,
                            "options": [{"choice": "Chỉ sơ chế", "label": choices[0][0], "quote_index": choices[0][1]},
                                        {"choice": "Đã chế biến", "label": choices[1][0],
                                         "quote_index": choices[1][1]}]}
    assert_strict_objects(response_format_for(bound_case_answer(s, clarify=True))["json_schema"]["schema"])
    d = deps(base_gateway(answer=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v18", support="v17")
    generated = await generation_nodes(d, None)["generate_with_citation"](s)
    assert generated["answer"]["clarification_view"]["field"] == "product_form"
    assert "Khi needs_clarification=true, điền clarification" in d.gateway.calls[0]["system"]
    decided = await decision_nodes(d, None)["escalation_check"]({**s, **generated})
    out = decided["response"]
    assert out["status"] == "needs_clarification" and out["clarification_field"] == "product_form"
    assert out["clarification"] == raw["clarification"]["question"]
    assert len(out["clarification_options"]) == 2 and '"' in out["answer"] and out["citations"]


def test_two_cases_stated_by_one_sentence_share_it_and_quote_it_once():
    view, reason = checked_clarification(clarification(options=[
        {"choice": "Cá nhân cư trú", "label": "C1", "quote_index": 2},
        {"choice": "Cá nhân không cư trú", "label": "C1", "quote_index": 2}]), "recipient_residency", STATE)
    assert reason is None
    text, extra = written_clarification(view, CHUNKS)
    assert text.count(MADE) == 1 and "xem câu trên" not in text
    assert text.splitlines()[-1] == f"- Cá nhân cư trú / Cá nhân không cư trú → 10%: \"{MADE}\" [C1]"
    assert len(extra["citations"]) == 1


def test_grounded_fallback_asks_about_the_unknown_conditions_own_sentence():
    from app.modules.tax_qa.workflows.case_resolution import grounded_clarification
    from app.modules.tax_qa.workflows.nodes.decision import grounded_question
    state = {**STATE, "request_units": [{"unit_id": "U1", "request_quote": "quyết toán thay cho lao động thời vụ"}]}
    answer = {"case_assessments": [{"unit_id": "U1", "conditions": [
        {"field": "performance_status", "state": "unknown", "label": "C1", "quote": RAW}]}]}
    ground = grounded_clarification(answer, "performance_status", state)
    question, text, extra = grounded_question(ground, CHUNKS)
    assert "\"quyết toán thay cho lao động thời vụ\"" in question and question.endswith("?")
    assert f"\"{RAW}\" [C1]" in text and extra["citations"][0]["quote"] == RAW
    assert grounded_clarification(answer, "taxable_income", state) is None  # value field: template
    assert grounded_clarification(answer, "product_form", state) is None  # no unknown condition for that field


async def test_v18_decision_uses_the_grounded_question_when_none_was_written():
    from app.modules.tax_qa.application.ports import PromptVersions
    from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes
    from tests.unit.test_tax_qa_graph import base_gateway, deps
    d = deps(base_gateway(), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v18", support="v17")
    state = {**STATE, "trace_id": "t", "answer": {"needs_clarification": True, "missing_field": "product_form",
             "confidence": .3, "clarification_view": None, "case_assessments": [{"unit_id": "U1", "conditions": [
                 {"field": "product_form", "state": "unknown", "label": "C1", "quote": RAW}]}]}}
    out = (await decision_nodes(d, None)["escalation_check"](state))["response"]
    assert out["clarification_field"] == "product_form" and "[C1]" in out["clarification"]
    assert RAW in out["answer"] and out["citations"]
    d.prompts = PromptVersions(rewrite="v19", answer="v17", support="v17")
    legacy = (await decision_nodes(d, None)["escalation_check"](state))["response"]
    assert legacy["clarification"] == QUESTIONS["product_form"]


def test_checker_schema_carries_a_clarification_only_for_v18():
    from app.modules.tax_qa.workflows.case_resolution import with_case_checks
    from app.modules.tax_qa.workflows.support_contract import GroundedSupportResult
    assert "clarification" in with_case_checks(GroundedSupportResult, STATE, clarify=True).model_fields
    assert "clarification" not in with_case_checks(GroundedSupportResult, STATE).model_fields


async def test_checker_that_finds_a_fact_unknown_words_the_question_itself():
    from app.modules.tax_qa.application.ports import PromptVersions
    from app.modules.tax_qa.domain.citations import source_quote_blocks_v2
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    from app.shared.tracing import TraceContext
    from tests.unit.test_case_resolution import state as case_state
    from tests.unit.test_case_resolution import verdict
    from tests.unit.test_tax_qa_graph import base_gateway, deps

    s = case_state()
    for c in s["context_chunks"]:
        c["quote_choices"] = source_quote_blocks_v2(c["content"])
    raw = verdict(s)
    label = s["context_chunks"][0]["label"]
    product = s["question"].split()[0]
    raw["clarification"] = {"question": f"{product} bên anh/chị chỉ sơ chế hay đã chế biến?",
                            "asked_about_quote": product,
                            "options": [{"choice": "Chỉ sơ chế", "label": label, "quote_index": 1},
                                        {"choice": "Đã chế biến", "label": label, "quote_index": 2}]}
    d = deps(base_gateway(verify=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v18", support="v17")
    trace = TraceContext()
    update = await verification_nodes(d, trace)["verify_support"](s)
    assert update["answer"]["needs_clarification"] and update["answer"]["missing_field"] == "product_form"
    view = update["answer"]["clarification_view"]
    assert view["question"] == raw["clarification"]["question"] and len(view["options"]) == 2
    assert "điền clarification để hỏi đúng dữ kiện của condition unknown" in d.gateway.calls[0]["system"]
    assert any(e.node_name == "case_clarification" for e in trace.events)
