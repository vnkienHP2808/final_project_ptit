from datetime import date

import pytest

from app.graphs.tax_qa.clarification import clarification_for
from app.graphs.tax_qa.graph import run_tax_qa
from app.graphs.tax_qa.schemas import AnswerResult, IntentResult, SupportResult
from tests.unit.test_answer_grounding import REAL_QUOTE
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


def cited_answer(**updates):
    return AnswerResult(
        answer=updates.pop("answer", "Nguồn hỗ trợ nhận định này [C1]."),
        citations=[{"label": "C1", "quote": REAL_QUOTE}],
        confidence=0.95,
        **updates,
    )


async def test_history_company_and_date_reach_both_answer_and_checker():
    gateway = base_gateway()
    req = {
        **request(),
        "history": [{"role": "user", "content": "CONFIRMED_PURPOSE"}],
        "company_context": {"tax_method": "COMPANY_METHOD"},
        "on_date": date(2024, 6, 30),
    }
    await run_tax_qa(req, deps(gateway, FakeRetrieval([retrieved("a", 0.8)])))
    for task in ("answer", "verify"):
        prompt = next(c["user"] for c in gateway.calls if c["task"] == task)
        assert all(value in prompt for value in ("CONFIRMED_PURPOSE", "COMPANY_METHOD", "2024-06-30"))


async def test_a_date_that_does_not_exist_stops_before_rewrite_or_retrieval():
    gateway, retrieval = base_gateway(), FakeRetrieval([retrieved("a", 0.8)])
    result = await run_tax_qa(
        {**request("Quy định ngày 31/02/2024?"), "on_date": date(2026, 10, 21)}, deps(gateway, retrieval)
    )
    assert result["status"] == "needs_clarification"
    assert result["clarification"] == clarification_for("application_date")
    assert [c["task"] for c in gateway.calls] == ["intent"] and retrieval.search_calls == []


async def test_the_year_a_question_names_is_the_one_searched():
    gateway, retrieval = base_gateway(), FakeRetrieval([retrieved("a", 0.8)])
    await run_tax_qa({**request("Quy định năm 2024?"), "on_date": date(2026, 10, 21)}, deps(gateway, retrieval))
    assert {str(date(2024, 12, 31))} == {str(c["on_date"]) for c in retrieval.search_calls}


async def test_unlabelled_advice_cannot_ride_inside_a_follow_up_question():
    reply = AnswerResult(
        answer="",
        confidence=0.9,
        needs_clarification=True,
        missing_field="revenue",
        clarification_question="Thuế suất là 99%. Doanh thu bao nhiêu?",
    )
    result = await run_tax_qa(request(), deps(base_gateway(answer=reply), FakeRetrieval([retrieved("a", 0.8)])))
    assert result["clarification"] == clarification_for("revenue")
    assert "99%" not in str(result)


async def test_date_mentions_do_not_bypass_out_of_scope_classification():
    gateway = base_gateway(intent=IntentResult(intent="out_of_scope", confidence=1))
    result = await run_tax_qa(
        {**request("Dự báo thời tiết năm 2024?"), "on_date": date(2026, 10, 21)},
        deps(gateway, FakeRetrieval([])),
    )
    assert result["status"] == "out_of_scope" and result["clarification"] is None


async def test_uncited_statement_is_checked_and_removed_without_removing_supported_statement():
    reply = cited_answer(answer="Có căn cứ [C1]. Được miễn mọi thuế mà không có căn cứ.")
    bad = SupportResult(checked_claims=[1, 2], unsupported_claims=[2])
    gateway = base_gateway(
        answer=[reply, reply.model_copy()], verify=[bad, bad.model_copy(), SupportResult(checked_claims=[1])]
    )
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("a", 0.8)])))
    assert result["answer"] == "Có căn cứ [C1]."
    assert result["needs_expert"] is True
    checker = next(c["user"] for c in gateway.calls if c["task"] == "verify")
    assert "2. Được miễn mọi thuế mà không có căn cứ." in checker


@pytest.mark.parametrize(
    "verdict",
    [
        SupportResult(),
        SupportResult(checked_claims=[1, 1]),
        SupportResult(checked_claims=[1], unsupported_claims=[99]),
        SupportResult(checked_claims=[1], unsupported=[{"label": "C99", "reason": "unknown"}]),
        SupportResult(checked_claims=[1], unsupported_caveats=[99]),
    ],
)
async def test_checker_must_cover_all_claims_and_reference_only_real_ids(verdict):
    reply = cited_answer()
    gateway = base_gateway(answer=[reply, reply.model_copy()], verify=verdict)
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("a", 0.8)])))
    assert result["status"] == "error" and result["error_code"] == "verification_unavailable"
    assert result["citations"] == [] and not result["needs_expert"]
