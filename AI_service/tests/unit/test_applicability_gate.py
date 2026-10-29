"""Unknown user facts cannot be supplied by a correct quote, a caveat or a permissive checker."""

import pytest

from app.modules.tax_qa.domain.applicability import application_risks, business_type, has_asset_use, has_unit_accounting
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.schemas import AnswerResult
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved

HOUSEHOLD = "Hộ kinh doanh thông báo địa điểm kinh doanh mới cho cơ quan quản lý."
ASSET = "Tài sản vượt giới hạn chỉ khấu trừ phần trong giới hạn (trừ tài sản dùng để kinh doanh vận chuyển)."


def dependencies(source, text, **answer_kw):
    answer = AnswerResult(answer=text, citations=[{"label": "C1", "quote": source}], confidence=1, **answer_kw)
    # base_gateway's checker explicitly passes every claim, unless the code gate intercepts it.
    gateway = base_gateway(answer=answer)
    return deps(gateway, FakeRetrieval([retrieved("synthetic", 0.9, content=source)]))


def case(question, **kw):
    return {**request(question), "company_context": {}, **kw}


async def test_unknown_business_type_is_asked_even_if_checker_would_pass():
    dep = dependencies(HOUSEHOLD, "Bạn phải thông báo địa điểm mới cho cơ quan quản lý [C1].")
    result = await run_tax_qa(case("Tôi mở quán và muốn thêm điểm bán thì cần báo ai?"), dep)
    assert result["status"] == "needs_clarification" and "doanh nghiệp hay hộ" in result["clarification"]
    assert result["citations"] == [] and "phải thông báo" not in result["answer"]
    assert sum(c["task"] == "answer" for c in dep.gateway.calls) == 2
    assert not any(c["task"] == "verify" for c in dep.gateway.calls)


async def test_known_corporate_fact_requires_another_source_not_the_same_question_again():
    dep = dependencies(HOUSEHOLD, "Bạn phải thông báo địa điểm mới cho cơ quan quản lý [C1].")
    result = await run_tax_qa(case("Công ty tôi mở thêm điểm bán thì cần báo ai?"), dep)
    assert result["status"] == "insufficient_evidence" and result["needs_expert"]
    assert result["clarification"] is None and result["citations"] == []


async def test_explicit_household_user_fact_allows_the_scoped_answer():
    dep = dependencies(HOUSEHOLD, "Bạn phải thông báo địa điểm mới cho cơ quan quản lý [C1].")
    result = await run_tax_qa(case("Hộ kinh doanh của tôi mở thêm điểm bán."), dep)
    assert result["status"] == "answered" and result["citations"]


async def test_asset_exception_requires_use_before_a_personal_conclusion():
    dep = dependencies(ASSET, "Như vậy, xe của bạn chỉ được khấu trừ phần trong giới hạn [C1].", caveats=[ASSET])
    result = await run_tax_qa(case("Công ty tôi mới mua một chiếc xe, có được khấu trừ hết không?"), dep)
    assert result["status"] == "needs_clarification" and "mục đích" in result["clarification"]
    assert result["citations"] == []


async def test_company_industry_is_not_proof_of_this_assets_use():
    dep = dependencies(ASSET, "Như vậy, xe của bạn chỉ được khấu trừ phần trong giới hạn [C1].")
    result = await run_tax_qa(
        case(
            "Công ty tôi mua xe thì khấu trừ thế nào?",
            company_context={"business_type": "Công ty", "industry": "vận tải"},
        ),
        dep,
    )
    assert result["status"] == "needs_clarification"


async def test_confirmed_asset_use_in_user_history_allows_answer():
    dep = dependencies(ASSET, "Như vậy, xe của bạn chỉ được khấu trừ phần trong giới hạn [C1].")
    result = await run_tax_qa(
        case("Xe của tôi được khấu trừ thế nào?", history=[{"role": "user", "content": "Chỉ dùng trong văn phòng."}]),
        dep,
    )
    assert result["status"] == "answered"


async def test_assistant_history_does_not_establish_user_facts():
    dep = dependencies(ASSET, "Như vậy, xe của bạn chỉ được khấu trừ phần trong giới hạn [C1].")
    result = await run_tax_qa(
        case(
            "Xe của tôi được khấu trừ thế nào?", history=[{"role": "assistant", "content": "Chỉ dùng trong văn phòng."}]
        ),
        dep,
    )
    assert result["status"] == "needs_clarification"


@pytest.mark.parametrize(
    "text",
    [
        "Nếu bạn dùng tài sản để kinh doanh vận chuyển thì không áp dụng giới hạn [C1].",
        "Tài sản vượt giới hạn chỉ khấu trừ phần trong giới hạn; "
        "tài sản dùng để kinh doanh vận chuyển được loại trừ [C1].",
    ],
)
async def test_explicit_conditional_or_general_rule_does_not_require_personal_fact(text):
    result = await run_tax_qa(case("Tôi hỏi về quy định khấu trừ tài sản?"), dependencies(ASSET, text))
    assert result["status"] == "answered"


async def test_retry_can_replace_personal_conclusion_with_explicit_conditions():
    dep = dependencies(ASSET, "Như vậy, xe của bạn chỉ được khấu trừ phần trong giới hạn [C1].")
    bad = dep.gateway.responses["answer"]
    fixed = bad.model_copy(
        update={"answer": "Nếu bạn dùng tài sản để kinh doanh vận chuyển thì ngoại lệ áp dụng [C1]."}
    )
    dep.gateway.responses["answer"] = [bad, fixed]
    result = await run_tax_qa(case("Xe của tôi được khấu trừ thế nào?"), dep)
    assert result["status"] == "answered"


@pytest.mark.parametrize(
    "fact",
    [
        "Nếu xe dùng để kinh doanh vận chuyển thì sao?",
        "Xe chưa rõ dùng vào mục đích nào.",
        "Xe không dùng để kinh doanh vận chuyển.",
    ],
)
def test_hypothetical_or_partial_negative_fact_does_not_select_a_purpose(fact):
    assert not has_asset_use({"question": fact})


def test_assistant_business_type_is_ignored_but_user_confirmation_can_refine_profile():
    assert business_type({"history": [{"role": "assistant", "content": "Tôi là hộ kinh doanh."}]}) is None
    assert (
        business_type(
            {
                "company_context": {"business_type": "Công ty"},
                "history": [{"role": "user", "content": "Tôi là hộ kinh doanh."}],
            }
        )
        == "household"
    )


async def test_kept_text_cannot_bypass_gate_after_a_failed_retry():
    dep = dependencies(ASSET, "Như vậy, xe của bạn chỉ được khấu trừ phần trong giới hạn [C1].")
    answer = dep.gateway.responses["answer"].model_dump()
    state = {
        **case("Xe của tôi được khấu trừ thế nào?"),
        "answer": answer,
        "retry_count": 1,
        "context_chunks": [{"label": "C1", "content": ASSET}],
    }
    result = await make_nodes(dep, None)["verify_kept"](state)
    assert result["answer"]["needs_clarification"] and result["answer"]["citations"] == []


def test_explicit_purchase_purpose_is_a_fact_but_an_emphatic_negative_is_not_complete_use():
    assert has_asset_use({"question": "Công ty tôi mua xe để kinh doanh vận tải."})
    assert not has_asset_use({"question": "Xe không hề dùng vào kinh doanh vận tải."})


def test_unrelated_uncited_source_cannot_create_a_missing_fact():
    state = {
        "question": "Xe của tôi được khấu trừ thế nào?",
        "context_chunks": [
            {"label": "C1", "content": "Quy định tổng hợp không có ngoại lệ."},
            {"label": "C2", "content": ASSET},
        ],
    }
    answer = {
        "answer": "Xe của bạn áp dụng quy định tổng hợp [C1].",
        "citations": [{"label": "C1", "quote": "Quy định tổng hợp không có ngoại lệ."}],
    }
    assert application_risks(state, answer) == []


@pytest.mark.parametrize("deduction", ["khấu trừ", "khấu  trừ", "được trừ"])
def test_deduction_word_is_not_an_exception(deduction):
    text = f"Tài sản {deduction} khi sử dụng cho công việc."
    state = {"question": "Xe của tôi được khấu trừ thế nào?", "context_chunks": [{"label": "C1", "content": text}]}
    assert (
        application_risks(
            state, {"answer": "Xe của bạn áp dụng quy tắc này [C1].", "citations": [{"label": "C1", "quote": text}]}
        )
        == []
    )


def test_same_company_does_not_confirm_dependent_accounting_but_explicit_user_fact_does():
    source = "Cơ sở hạch toán phụ thuộc, chi nhánh, cửa hàng thực hiện kê khai theo quy định."
    answer = {"answer": "Địa điểm kinh doanh là cơ sở hạch toán phụ thuộc, nên thực hiện kê khai. [C1]",
              "citations": [{"label": "C1", "quote": source}], "caveats": [],
              "evidence_bindings": {"claims": [[1]], "caveats": []}}
    state = {"question": "Địa điểm mới vẫn cùng công ty, chỉ khác địa chỉ.",
             "context_chunks": [{"label": "C1", "content": source}]}
    assert {r.field for r in application_risks(state, answer)} == {"unit_accounting"}
    state["question"] = "Địa điểm mới hạch toán phụ thuộc. Hướng dẫn kê khai?"
    assert not application_risks(state, answer)
    answer["answer"] = "Nếu địa điểm kinh doanh là cơ sở hạch toán phụ thuộc, thì thực hiện kê khai. [C1]"
    state["question"] = "Địa điểm mới cùng công ty."
    assert not application_risks(state, answer)


@pytest.mark.parametrize("text", ["Nếu địa điểm hạch toán phụ thuộc thì sao?", "Địa điểm hạch toán phụ thuộc?",
                                  "Địa điểm hạch toán phụ thuộc hay độc lập?", "Chưa hạch toán phụ thuộc."])
def test_accounting_question_or_hypothesis_does_not_become_confirmed_fact(text):
    assert not has_unit_accounting({"question": text})


def test_accounting_mode_of_an_old_location_is_not_inherited_by_a_new_topic():
    state = {"question": "Mở một địa điểm khác.",
             "history": [{"message_id": "u1", "role": "user", "content": "Chi nhánh cũ hạch toán phụ thuộc."}],
             "conversation_resolution": {"mode": "new_topic", "related_turn_ids": [], "active_facts": []}}
    assert not has_unit_accounting(state)


def test_short_accounting_reply_is_accepted_only_after_the_specific_clarification():
    from app.modules.tax_qa.domain.clarification import clarification_for
    state = {"question": "Phụ thuộc",
             "history": [{"role": "assistant", "content": clarification_for("unit_accounting")}]}
    assert has_unit_accounting(state)
    assert not has_unit_accounting({"question": "Phụ thuộc"})


def test_confirmed_short_slot_answer_survives_history_window_with_source_and_scope():
    from datetime import date

    from app.modules.tax_qa.domain.clarification import clarification_for
    from app.modules.tax_qa.domain.conversation_memory import completed_memory
    current = {"current_turn_id": "reply", "question": "Phụ thuộc", "on_date": date(2026, 10, 27),
               "history": [{"role": "assistant", "content": clarification_for("unit_accounting")}],
               "conversation_resolution": {"requests": [], "facts": [], "inherited_date": None}}
    memory = completed_memory(current, {"status": "answered"})
    assert memory["requests"][0]["confirmed_fields"] == {"unit_accounting": "phụ thuộc"}
    followup = {"question": "Cần kê khai thế nào?", "conversation_resolution": {
        "mode": "follow_up", "related_turn_ids": ["reply"], "requests": memory["requests"], "active_facts": []}}
    assert has_unit_accounting(followup)
    followup["conversation_resolution"]["mode"] = "new_topic"
    followup["conversation_resolution"]["related_turn_ids"] = []
    assert not has_unit_accounting(followup)
