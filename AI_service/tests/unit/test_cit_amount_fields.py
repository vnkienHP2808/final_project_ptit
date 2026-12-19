"""CIT amounts need their own fact field: revenue sets the rate, taxable income sets the amount.

Before `taxable_income` existed the model filed "thu nhập tính thuế 500 triệu" under `tax_method`, so a missing
figure could only be asked with the tax-method question. All tests use local fixtures and fake gateways.
"""

import json
from datetime import date
from types import SimpleNamespace
from typing import get_args
from unittest.mock import AsyncMock

import pytest

from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.clarification import (
    CASE_FIELD_GUIDE,
    FACT_FIELD_GUIDE,
    QUESTIONS,
    SpecificMissingField,
    clarification_for,
)
from app.modules.tax_qa.workflows.case_resolution import CaseCondition, bound_case_answer, fact_sources
from app.modules.tax_qa.workflows.conversation_rewrite import FactProposal
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.request_units import unit_sources
from tests.unit.test_case_resolution import state as product_state
from tests.unit.test_case_resolution import wire_check
from tests.unit.test_product_chat import PRODUCT, uow
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, retrieved

RATE = "Thuế suất 15% áp dụng đối với doanh nghiệp có tổng doanh thu năm trước liền kề không quá 3 tỷ đồng."
FORMULA = "Số thuế phải nộp được tính bằng thu nhập tính thuế nhân với thuế suất."
SOURCE = f"{RATE} {FORMULA}"
REVENUE_QUOTE = "tổng doanh thu năm 2025 là 2,5 tỷ đồng"
FIRST = f"Siêu thị của tôi có {REVENUE_QUOTE}. Năm 2026 phải nộp bao nhiêu thuế TNDN?"
SECOND = "Thu nhập tính thuế năm 2026 là 500 triệu đồng."


def test_taxable_income_is_a_specific_field_with_its_own_question():
    assert "taxable_income" in get_args(SpecificMissingField)
    question = clarification_for("taxable_income")
    assert "Thu nhập tính thuế" in question and question != QUESTIONS["tax_method"]
    assert "doanh thu" in question  # tells the user the figure is not revenue


def test_strict_schemas_accept_taxable_income_for_conditions_facts_and_the_provider_wire():
    CaseCondition.model_validate({"label": "C1", "quote": FORMULA, "field": "taxable_income", "state": "unknown",
                                  "facts": [], "reason": "Cần thu nhập tính thuế để tính số tiền."})
    FactProposal.model_validate({"field": "taxable_income", "quote": SECOND, "source_turn_id": "u2",
                                 "period": "2026", "assertion": "reported", "replaces_fact_ids": []})
    wire = json.dumps(response_format_for(bound_case_answer({"request_units": [], "context_chunks": []})))
    assert '"taxable_income"' in wire


def conditions(index: int) -> list[dict]:
    revenue = {"field": "revenue", "state": "known", "label": "C1", "quote": RATE,
               "facts": [{"source_id": "user:u1", "quote": REVENUE_QUOTE}],
               "reason": "Doanh thu năm trước liền kề (2025) quyết định mức thuế suất của năm 2026."}
    income = {"field": "taxable_income", "state": "unknown" if index == 1 else "known", "label": "C1",
              "quote": FORMULA, "facts": [] if index == 1 else [{"source_id": "user:u2", "quote": SECOND}],
              "reason": "Số tiền thuế tính trên thu nhập tính thuế, không tính trên doanh thu."}
    return [revenue, income]


@pytest.mark.parametrize("optimized", [False, True])
async def test_amount_without_taxable_income_asks_that_field_then_completes_the_same_task(optimized):
    history, memory = [], {}
    for index, question in enumerate((FIRST, SECOND), 1):
        current_id = f"u{index}"
        s = {"current_turn_id": current_id, "question": question, "history": history,
             "conversation_memory": memory, "selected_products": [], "on_date": date(2026, 10, 28),
             "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case"}],
             "context_chunks": [{"label": "C1", "content": SOURCE}]}
        check = {"unit_id": "U1", "status": "missing_facts" if index == 1 else "resolved",
                 "rule_evidence": [] if index == 1 else [{"label": "C1", "quote": RATE},
                                                         {"label": "C1", "quote": FORMULA}],
                 "conditions": conditions(index), "reason": "Đối chiếu mức thuế và cách tính với dữ kiện."}
        statements = [] if index == 1 else [
            {"text": "Doanh thu năm 2025 là 2,5 tỷ đồng nên mức thuế suất của năm 2026 là 15%.",
             "evidence": [{"label": "C1", "quote_index": 1}]},
            {"text": "Số thuế phải nộp bằng thu nhập tính thuế nhân với thuế suất 15%.",
             "evidence": [{"label": "C1", "quote_index": 2}]}]
        answer = {"statements": statements, "confidence": .8, "needs_clarification": index == 1,
                  "missing_field": "taxable_income" if index == 1 else None,
                  "case_assessments": [wire_check(check, s)]}
        source_id = next(u["source_id"] for u in unit_sources(s) if u["source_turn_id"] == "u1")
        gateway = base_gateway(answer=answer, rewrite={"query": "Thuế TNDN phải nộp năm 2026", "keywords": [],
            "search_queries": [], "requested_outputs": [], "conversation": {
                "mode": "new_topic" if index == 1 else "clarification",
                "related_turn_ids": [] if index == 1 else ["u1"], "facts": [], "fact_ids": [],
                "tax_type": "CIT", "inherit_date_from": None},
            "units": [{"source_id": source_id, "query": "Thuế TNDN phải nộp năm 2026",
                       "fallback_query": "Thuế suất và cách tính thuế TNDN", "tax_type": "CIT", "keywords": [],
                       # rewrite v19 (optimized) with legal_query on by default answers this field too (Báo cáo 9.121)
                       **({"legal_query": "Thuế thu nhập doanh nghiệp phải nộp của doanh nghiệp năm 2026"}
                          if optimized else {}),
                       "application_intent": "apply_to_case"}]})
        if index == 2:
            gateway.set("verify", {"claim_evidence": [{"item_id": i, "supported": True, "citation_indices": [i],
                                                       "reason": ""} for i in (1, 2)],
                "caveat_evidence": [], "source_conflicts": [], "unresolved_conditions": [],
                "omitted_conditions": [], "case_checks": [wire_check(check, s)],
                "request_checks": [{"unit_id": "U1", "request_quote": FIRST, "status": "answered",
                                    "claim_ids": [1, 2], "label": "", "quote": ""}]})

        class Retrieval(FakeRetrieval):
            async def hybrid_search(self, *args, **kwargs):
                return self.candidates

        d = deps(gateway, Retrieval([retrieved("cit", .9, content=SOURCE)]))
        d.settings = d.settings.model_copy(update={"tax_qa_case_resolution_enabled": True,
                                                  "tax_qa_latency_optimization_enabled": optimized})
        result = await run_tax_qa({"session_id": "test-cit-amount", "question": question, "history": history,
                                   "conversation_memory": memory, "current_turn_id": current_id}, d)
        systems = {c["task"]: c["system"] for c in gateway.calls}
        assert FACT_FIELD_GUIDE.strip() in systems["rewrite"]
        assert CASE_FIELD_GUIDE.strip() in systems["answer"]
        memory = result["_conversation_state"]
        if index == 1:
            assert result["status"] == "needs_clarification"
            assert result["clarification"] == clarification_for("taxable_income")  # not the tax-method question
            assert memory["requests"][-1]["task"]["pending_field"] == "taxable_income"
        else:
            assert CASE_FIELD_GUIDE.strip() in systems["verify"]
            assert result["status"] == "answered"
            assert memory["requests"][-1]["task"]["root_turn_ids"] == ["u1"]  # same task, revenue still usable
        history += [{"role": "user", "message_id": current_id, "content": question},
                    {"role": "assistant", "content": result.get("clarification") or result["answer"],
                     "conversation_state": memory}]


def seed_rows():
    return [{**PRODUCT, "id": 4, "name": "Banh quy bo", "variants": [{"id": 4, "sku": "TEST-COOKIE-001"}]},
            {**PRODUCT, "id": 6, "name": "Sach ke toan", "variants": [{"id": 6, "sku": "TEST-BOOK-001"}]}]


def awaiting(field: str) -> list[dict]:
    return [{"role": "user", "message_id": "u1", "content": FIRST},
            {"role": "assistant", "content": "Em cần làm rõ dữ kiện.", "clarification": clarification_for(field),
             "conversation_state": {"requests": [{"turn_id": "u1", "question": FIRST,
                                                  "task": {"root_turn_ids": ["u1"], "pending_field": field}}]}}]


LIVE_REPLY = "Thu nhập tính thuế TNDN năm 2026 của công ty đã xác định là 500 triệu đồng, toàn bộ từ hoạt động bán lẻ."


@pytest.mark.parametrize("history", [awaiting("taxable_income"), []], ids=["reply-to-pending-field", "first-turn"])
@pytest.mark.parametrize("question", [
    LIVE_REPLY,  # live 28/10: "toàn bộ" -> "toan", "bo" matched the two seed products below
    "Thuế TNDN tính trên toàn bộ thu nhập của doanh nghiệp phải không?",
    "Theo chế độ kế toán, thuế GTGT đầu vào được hạch toán thế nào?",
])
async def test_partial_word_matches_never_stop_a_question_and_travel_as_hints(history, question):
    database = uow()
    database.chat.recent_history.return_value = history
    workflow = AsyncMock(return_value={"answer": "Sourced answer", "needs_expert": False})
    reader = SimpleNamespace(products=AsyncMock(return_value=seed_rows()))
    await ChatService(lambda: database, workflow, 4, reader).ask("s", question, {}, 7)
    forwarded = workflow.call_args.args[0]
    assert workflow.await_count == 1 and not forwarded.get("selected_products")
    # hints at most, not a decision; since 16/11 a fragment ("toàn bộ" -> "Banh quy bo") is not even a hint
    assert {c["id"] for c in forwarded.get("product_candidates", [])} <= {4, 6}


async def test_several_exact_names_still_stop_with_a_picker():
    rows = [*seed_rows(), {**PRODUCT, "id": 7, "name": "Banh quy bo", "variants": [{"id": 7, "sku": "COOKIE-2"}]}]
    database = uow()
    workflow = AsyncMock()
    reader = SimpleNamespace(products=AsyncMock(return_value=rows))
    result = await ChatService(lambda: database, workflow, 4, reader).ask("s", "Thuế suất bánh quy bơ?", {}, 7)
    assert workflow.await_count == 0 and result["status"] == "needs_clarification"
    assert {c["id"] for c in result["product_resolution"]["candidates"]} == {4, 7}


async def test_when_the_analysis_needs_a_product_the_partial_hints_become_the_picker():
    s = {"current_turn_id": "u1", "question": "Thuế suất bánh quy là bao nhiêu?", "history": [],
         "conversation_memory": {}, "selected_products": [], "on_date": date(2026, 10, 28),
         "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case"}],
         "context_chunks": [{"label": "C1", "content": SOURCE}]}
    check = {"unit_id": "U1", "status": "missing_facts", "rule_evidence": [], "reason": "Cần biết hàng cụ thể.",
             "conditions": [{"field": "product", "state": "unknown", "label": "C1", "quote": RATE, "facts": [],
                             "reason": "Mức thuế phụ thuộc hàng hóa cụ thể đang hỏi."}]}
    answer = {"statements": [], "confidence": .3, "needs_clarification": True, "missing_field": "product",
              "case_assessments": [wire_check(check, s)]}
    source_id = next(u["source_id"] for u in unit_sources(s))
    gateway = base_gateway(answer=answer, rewrite={"query": "Thuế suất bánh quy", "keywords": [], "search_queries": [],
        "requested_outputs": [], "conversation": {"mode": "new_topic", "related_turn_ids": [], "facts": [],
            "fact_ids": [], "tax_type": "VAT", "inherit_date_from": None},
        "units": [{"source_id": source_id, "query": "Thuế suất bánh quy", "fallback_query": "Thuế suất hàng hóa",
                   "tax_type": "VAT", "keywords": [], "application_intent": "apply_to_case"}]})

    class Retrieval(FakeRetrieval):
        async def hybrid_search(self, *args, **kwargs):
            return self.candidates

    d = deps(gateway, Retrieval([retrieved("rate", .9, content=SOURCE)]))
    d.settings = d.settings.model_copy(update={"tax_qa_case_resolution_enabled": True})
    hints = [{"id": 4, "name": "Banh quy bo", "skus": ["TEST-COOKIE-001"]}]
    result = await run_tax_qa({"session_id": "s", "question": s["question"], "history": [], "conversation_memory": {},
                               "current_turn_id": "u1", "product_candidates": hints}, d)
    assert result["status"] == "needs_clarification" and result["clarification"] == clarification_for("product")
    assert result["product_resolution"]["status"] == "ambiguous"
    assert result["product_resolution"]["candidates"] == hints
    assert result["_conversation_state"]["product_resolution"]["candidates"] == hints  # next turn picks from these


async def test_exact_product_name_in_a_pending_reply_still_selects_the_product():
    database = uow()
    database.chat.recent_history.return_value = awaiting("product_form")
    workflow = AsyncMock(return_value={"answer": "Sourced answer", "needs_expert": False})
    reader = SimpleNamespace(products=AsyncMock(return_value=seed_rows()))
    await ChatService(lambda: database, workflow, 4, reader).ask("s", "Thuế bánh quy bơ dạng đóng gói?", {}, 7)
    assert [p["id"] for p in workflow.call_args.args[0]["selected_products"]] == [4]


def memory_state(superseded: bool = False) -> tuple[dict, dict]:
    revenue = {"fact_id": "cc793602935004936ca5", "field": "revenue", "quote": REVENUE_QUOTE, "period": "năm 2025",
               "source_turn_id": "u1", "assertion": "reported", "replaces_fact_ids": [],
               "superseded_by": "newer" if superseded else None}
    history = awaiting("taxable_income")
    state = {"current_turn_id": "u2", "question": SECOND, "history": history,
             "conversation_memory": {"facts": [revenue], "requests": history[1]["conversation_state"]["requests"]}}
    plan = {"mode": "clarification", "related_turn_ids": ["u1"], "tax_type": "CIT", "inherit_date_from": None,
            "fact_ids": [revenue["fact_id"], "f00dfacecafe00000000"],
            "facts": [{"field": "taxable_income", "quote": SECOND, "source_turn_id": "u2", "period": "năm 2026",
                       "assertion": "reported", "replaces_fact_ids": []}]}
    return state, plan


def test_an_unknown_selected_fact_id_is_ignored_instead_of_failing_the_turn():
    from app.modules.tax_qa.domain.conversation_memory import resolve_conversation

    state, plan = memory_state()
    decision = resolve_conversation(state, plan)
    assert decision["ignored_fact_ids"] == ["f00dfacecafe00000000"]
    assert {f["field"] for f in decision["active_facts"]} == {"revenue", "taxable_income"}


def test_the_model_sees_short_fact_aliases_and_they_map_back_to_the_saved_facts():
    from app.modules.tax_qa.domain.conversation_memory import prompt_memory, resolve_conversation

    state, plan = memory_state()
    shown = prompt_memory(state)
    assert shown["facts"][0]["fact_id"] == "F1" and "cc793602935004936ca5" not in json.dumps(shown)
    plan["fact_ids"] = ["F1"]
    decision = resolve_conversation(state, plan)
    assert decision["ignored_fact_ids"] == []
    assert "cc793602935004936ca5" in {f["fact_id"] for f in decision["active_facts"]}


def test_a_correction_can_name_the_replaced_fact_by_alias():
    from app.modules.tax_qa.domain.conversation_memory import resolve_conversation

    state, plan = memory_state()
    state["question"] = "Xin sửa lại: tổng doanh thu năm 2025 là 2,8 tỷ đồng."
    corrected = "tổng doanh thu năm 2025 là 2,8 tỷ đồng"
    plan.update(mode="correction", fact_ids=[], facts=[{"field": "revenue", "quote": corrected, "source_turn_id": "u2",
        "period": "năm 2025", "assertion": "reported", "replaces_fact_ids": ["F1"]}])
    decision = resolve_conversation(state, plan)
    old = next(f for f in decision["facts"] if f["fact_id"] == "cc793602935004936ca5")
    assert old["superseded_by"] and [f["quote"] for f in decision["active_facts"]] == [
        "tổng doanh thu năm 2025 là 2,8 tỷ đồng"]  # the old 2,5 tỷ is no longer active


def test_answer_style_never_asks_for_a_partial_conclusion_while_a_fact_is_unknown():
    from app.modules.tax_qa.domain.clarification import CASE_ANSWER_STYLE

    # Live 28/10 R3: an unscoped style rule made the model publish the rate alongside an unknown taxable income.
    first_rule, rest = CASE_ANSWER_STYLE.split("Chỉ khi mọi condition đã known", 1)
    assert "statements=[]" in first_rule and "needs_clarification=true" in first_rule
    assert "căn cứ chọn" in rest  # the basis-of-rate wording is limited to complete answers


def test_every_field_name_has_exactly_one_meaning_in_the_guides():
    from app.modules.tax_qa.domain.clarification import FACT_MEANINGS, FIELD_MEANINGS, MissingField

    assert set(FIELD_MEANINGS) == set(get_args(MissingField))
    assert set(FACT_MEANINGS) == set(get_args(FactProposal.model_fields["field"].annotation))
    assert all(f"\n{name} = " in CASE_FIELD_GUIDE for name in FIELD_MEANINGS)
    assert all(f"\n{name} = " in FACT_FIELD_GUIDE for name in FACT_MEANINGS)
    assert set(QUESTIONS) == set(get_args(MissingField))  # every askable field has its own question


def test_details_fits_a_known_fact_without_a_named_field_but_never_an_unknown_one():
    from app.modules.tax_qa.workflows.case_resolution import CaseAssessment, validate_assessments

    s = {"current_turn_id": "u1", "question": FIRST, "history": [], "conversation_memory": {},
         "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case"}],
         "context_chunks": [{"label": "C1", "content": SOURCE}]}

    def check(state: str) -> CaseAssessment:
        facts = [{"source_id": "user:u1", "quote": "Siêu thị của tôi"}] if state == "known" else []
        return CaseAssessment.model_validate({"unit_id": "U1", "status": "resolved" if state == "known" else
            "missing_facts", "rule_evidence": [{"label": "C1", "quote": RATE}] if state == "known" else [],
            "reason": "Đối chiếu dữ kiện.", "conditions": [{"field": "details", "state": state, "label": "C1",
                "quote": RATE, "facts": facts, "reason": "Dữ kiện không thuộc field nào khác."}]})

    validate_assessments([check("known")], s)
    with pytest.raises(ValueError, match="specific field"):
        validate_assessments([check("unknown")], s)

    # Errors say which unit and condition are wrong, so a schema repair (and the trace) can target it.
    mismatch = check("known").model_copy(update={"status": "missing_facts"})
    with pytest.raises(ValueError, match=r"unit_id=U1, status=missing_facts, conditions=details:known"):
        validate_assessments([mismatch], s)
    bare = check("known").model_copy(update={"conditions": [
        check("known").conditions[0].model_copy(update={"field": "revenue", "facts": []})]})
    with pytest.raises(ValueError, match=r"is unknown \(unit_id=U1, field=revenue, state=known\)"):
        validate_assessments([bare], s)


def test_a_superseded_selected_fact_is_still_rejected():
    from app.modules.tax_qa.domain.conversation_memory import resolve_conversation

    state, plan = memory_state(superseded=True)
    with pytest.raises(ValueError, match="superseded"):
        resolve_conversation(state, plan)


def test_corrected_taxable_income_hides_the_superseded_figure():
    s = product_state()
    uid = s["history"][0]["message_id"]
    s["history"][0]["content"] = old = "Thu nhập tính thuế năm 2026 là 500 triệu đồng."
    s["conversation_memory"]["requests"][0]["question"] = old
    s["conversation_memory"]["facts"] = [{"field": "taxable_income", "quote": old, "source_turn_id": uid,
                                          "superseded_by": "replacement"}]
    assert old not in fact_sources(s)["user:" + uid]


def test_a_hypothetical_figure_answers_its_own_if_question_and_is_never_asked_back():
    # Live 28/10: "Nếu doanh thu 2026 là 2,8 tỷ ... thì?" was answered by asking for the revenue, because the
    # prompt only said a hypothetical is unconfirmed. It is unconfirmed, and still the premise of its own question.
    from app.modules.tax_qa.workflows.case_resolution import CASE_INSTRUCTIONS
    from app.modules.tax_qa.workflows.nodes.common import conversation_context

    def context(*assertions):
        facts = [{"field": "revenue", "quote": "2,8 tỷ", "period": "", "assertion": a, "source_turn_id": "u1",
                  "fact_id": f"f{i}", "superseded_by": None} for i, a in enumerate(assertions)]
        return conversation_context({"current_turn_id": "u1", "question": FIRST, "history": [],
                                     "conversation_memory": {}, "conversation_resolution": {
                                         "mode": "new_topic", "related_turn_ids": [], "active_facts": facts}})

    hypothetical = context("reported", "hypothetical")
    assert "không hỏi lại chính dữ kiện đã được giả định" in hypothetical
    # ...and only then: an answer on reported facts must not be framed "theo giả định" (live 28/10).
    for text in (context("reported"), context()):
        assert "không gọi là giả định" in text and "không hỏi lại chính dữ kiện đã được giả định" not in text
    assert "là known cho chính câu hỏi giả định đó" in CASE_INSTRUCTIONS


def test_a_question_without_an_unknown_condition_is_rejected_with_what_was_assessed():
    # Live 28/10 (R16): needs_clarification=taxable_income with every condition known; the repair failed blind.
    s = {"current_turn_id": "u1", "question": FIRST, "history": [], "conversation_memory": {},
         "selected_products": [], "on_date": date(2026, 10, 28),
         "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case"}],
         "context_chunks": [{"label": "C1", "content": SOURCE}]}
    check = {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote": RATE}],
             "conditions": [conditions(2)[0]], "reason": "Đối chiếu mức thuế."}
    answer = {"statements": [], "confidence": .3, "needs_clarification": True, "missing_field": "taxable_income",
              "case_assessments": [wire_check(check, s)]}
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match=r"assessed: U1 status=resolved: revenue:known\)\. Either add that "
                                              r"condition as unknown"):
        bound_case_answer(s).model_validate(answer)


@pytest.mark.parametrize("asked", [False, True])
def test_an_unknown_condition_always_becomes_the_question_even_if_the_model_said_resolved(asked):
    # Live 28–29/10: status "resolved" next to its own unknown taxable_income failed two schema repairs. The
    # decision is derived from the conditions, only towards asking: the answer is dropped, the field is asked.
    s = {"current_turn_id": "u1", "question": FIRST, "history": [], "conversation_memory": {},
         "selected_products": [], "on_date": date(2026, 10, 28),
         "request_units": [{"unit_id": "U1", "application_intent": "apply_to_case"}],
         "context_chunks": [{"label": "C1", "content": SOURCE}]}
    check = {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote": RATE}],
             "conditions": conditions(1), "reason": "Đối chiếu mức thuế."}
    answer = {"statements": [{"text": "Mức thuế suất của năm 2026 là 15%.",
                              "evidence": [{"label": "C1", "quote_index": 1}]}],
              "confidence": .6, "needs_clarification": asked, "missing_field": "revenue" if asked else None,
              "case_assessments": [wire_check(check, s)]}
    result = bound_case_answer(s).model_validate(answer)
    assert result.needs_clarification and result.missing_field == "taxable_income"
    assert result.statements == [] and result.case_assessments[0].status == "missing_facts"
