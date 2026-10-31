"""A real quote or caveat must not rescue a conclusion with missing decisive facts.

Checker verdicts are canned: these test orchestration, not the LLM's ability to
detect the condition. Synthetic rules keep regression separate from holdout.
"""

import pytest

from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.schemas import AnswerResult, SupportResult
from app.prompts.registry import render_prompt
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved

QUOTE = "Tài sản trị giá trên 600 triệu chỉ được khấu trừ phần tương ứng 600 triệu."
CONDITION = "Trừ tài sản dùng để kinh doanh vận chuyển thì không áp dụng giới hạn này."
TIMING = "Thời điểm ghi nhận là thời điểm hoàn thành dịch vụ hoặc hoàn thành từng phần việc."


def draft(text="Tài sản của bạn chỉ được khấu trừ phần tương ứng 600 triệu [C1].", **kw):
    return AnswerResult(answer=text, confidence=0.99, citations=[{"label": "C1", "quote": QUOTE}], **kw)


def verdict(field="purpose", quote=CONDITION, **kw):
    condition = {
        "claim_id": 1,
        "label": "C1",
        "quote": quote,
        "missing_field": field,
        "branches": ["Áp dụng giới hạn nếu ngoài ngoại lệ.", "Không áp dụng giới hạn nếu thuộc ngoại lệ."],
        **kw,
    }
    # Even if the checker forgets unsupported_claims, the structured condition
    # itself invalidates the conclusion.
    return SupportResult(checked_claims=[1], unresolved_conditions=[condition])


def condition_deps(gateway, source=f"{QUOTE} {CONDITION}"):
    return deps(gateway, FakeRetrieval([retrieved("synthetic", 0.8, content=source)]))


async def test_source_supported_caveat_cannot_rescue_a_concrete_conclusion():
    bad = draft(caveats=[CONDITION])
    gateway = base_gateway(answer=[bad, bad.model_copy()], verify=verdict())
    result = await run_tax_qa(request("Tài sản giá 800 triệu được khấu trừ hết không?"), condition_deps(gateway))
    assert result["status"] == "needs_clarification"
    assert result["clarification"] == clarification_for("purpose")
    assert result["citations"] == [] and result["caveats"] == []
    assert "600 triệu" not in result["answer"] and result["confidence"] <= 0.3
    assert sum(c["task"] == "answer" for c in gateway.calls) == 2
    assert "purpose" in [c for c in gateway.calls if c["task"] == "answer"][1]["user"]


async def test_invoice_date_does_not_supply_service_completion_date():
    bad = AnswerResult(
        answer="Doanh thu phải ghi nhận năm nay [C1].",
        confidence=1,
        citations=[{"label": "C1", "quote": TIMING}],
    )
    gateway = base_gateway(answer=[bad, bad.model_copy()], verify=verdict("performance_status", TIMING))
    result = await run_tax_qa(
        request("Đã lập hóa đơn tháng 12, khách tháng 1 mới trả tiền thì ghi doanh thu năm nào?"),
        condition_deps(gateway, TIMING),
    )
    assert result["status"] == "needs_clarification"
    assert result["clarification"] == clarification_for("performance_status")
    assert "năm nay" not in result["answer"]


async def test_a_retry_may_answer_all_branches_without_asking_again():
    bad = draft()
    fixed = draft(
        "Ngoài trường hợp dùng để kinh doanh vận chuyển, giới hạn khấu trừ là 600 triệu [C1]; "
        "nếu dùng để kinh doanh vận chuyển thì không áp dụng giới hạn này [C1]."
    )
    gateway = base_gateway(answer=[bad, fixed], verify=[verdict(), SupportResult(checked_claims=[1, 2])])
    result = await run_tax_qa(request(), condition_deps(gateway))
    assert result["status"] == "answered" and result["clarification"] is None
    assert "nếu dùng" in result["answer"]


async def test_confirmed_fact_does_not_force_a_follow_up():
    gateway = base_gateway(answer=draft(), verify=SupportResult(checked_claims=[1]))
    req = {**request(), "history": [{"role": "user", "content": "Chỉ dùng trong văn phòng."}]}
    result = await run_tax_qa(req, condition_deps(gateway))
    assert result["status"] == "answered"
    assert sum(c["task"] == "answer" for c in gateway.calls) == 1
    assert "Chỉ dùng trong văn phòng" in next(c["user"] for c in gateway.calls if c["task"] == "verify")


@pytest.mark.parametrize(
    "updates",
    [
        {"claim_id": 99},
        {"label": "C99"},
        {"quote": "Điều kiện này do bộ kiểm tra bịa ra và không có trong nguồn."},
        {"branches": ["Giống nhau", "  GIỐNG NHAU  "]},
        {"branches": []},
    ],
)
async def test_invalid_condition_evidence_cannot_trigger_a_question(updates):
    bad = draft()
    gateway = base_gateway(answer=[bad, bad.model_copy()], verify=verdict(**updates))
    result = await run_tax_qa(request(), condition_deps(gateway))
    assert result["status"] == "error" and result["error_code"] == "verification_unavailable"
    assert result["citations"] == []
    assert result["clarification"] is None and not result["needs_expert"]


async def test_condition_found_only_when_rechecking_kept_text_is_still_enforced():
    gateway = base_gateway(verify=verdict())
    check = make_nodes(condition_deps(gateway), None)["verify_kept"]
    state = {
        "question": "Được khấu trừ bao nhiêu?",
        "answer": draft(caveats=[CONDITION]).model_dump(),
        "context_chunks": [
            {
                "label": "C1",
                "document_number": "SYNTHETIC",
                "document_title": "Synthetic",
                "structure_path": "Điều 1",
                "content": f"{QUOTE} {CONDITION}",
            }
        ],
    }
    result = await check(state)
    assert result["answer"]["needs_clarification"] is True
    assert result["answer"]["missing_field"] == "purpose"
    assert result["answer"]["answer"] == "" and result["answer"]["citations"] == []


async def test_omission_detected_during_kept_verification_withholds_the_text():
    gateway = base_gateway(verify=SupportResult(checked_claims=[1], omitted_exceptions=[CONDITION]))
    check = make_nodes(condition_deps(gateway), None)["verify_kept"]
    result = await check(
        {
            "question": "Khấu trừ bao nhiêu?",
            "answer": draft().model_dump(),
            "context_chunks": [
                {
                    "label": "C1",
                    "document_number": "SYNTHETIC",
                    "document_title": "Synthetic",
                    "structure_path": "Điều 1",
                    "content": f"{QUOTE} {CONDITION}",
                }
            ],
        }
    )
    assert result["answer"]["insufficient_context"] is True
    assert result["answer"]["citations"] == [] and "600 triệu" not in result["answer"]["answer"]


def test_current_prompts_expose_timing_scope_and_condition_checks():
    from app.modules.tax_qa.application.ports import PromptVersions

    versions = PromptVersions(answer="v9", support="v9")
    answer, _ = render_prompt(
        "answer_with_citation",
        versions.answer,
        on_date="2031-01-01",
        company_context="",
        history="",
        context="SOURCE",
        question="QUESTION",
        rewritten_query="QUERY",
        feedback="",
        answer_requirements="(không có)",
    )
    support, _ = render_prompt(
        "citation_support",
        versions.support,
        on_date="2031-01-01",
        company_context="",
        history="",
        question="QUESTION",
        answer="DRAFT",
        claims="1. DRAFT",
        passages="",
        caveats="",
        all_passages="SOURCE",
        policy_passages="",
        answer_requirements="(không có)",
    )
    assert versions.answer == "v9" and versions.support == "v9"
    assert "performance_status" in answer and "hoàn thành" in answer
    assert "unresolved_conditions" in support and "caveats" in support
    assert "từng đối tượng" in support
    assert "sắc thuế" in support
    assert "CĂN CỨ CẦN ĐỐI CHIẾU VÀ DẪN CÙNG NHẬN ĐỊNH" in answer


async def test_unknown_condition_does_not_select_an_arbitrary_field():
    first = verdict().unresolved_conditions[0]
    other = first.model_copy(update={"missing_field": "industry"})
    result = SupportResult(checked_claims=[1], unresolved_conditions=[first, other])
    bad = draft()
    gateway = base_gateway(answer=[bad, bad.model_copy()], verify=result)
    response = await run_tax_qa(request(), condition_deps(gateway))
    assert response["status"] == "insufficient_evidence" and response["clarification"] is None
    assert response["citations"] == []


async def test_broken_retry_cannot_salvage_a_claim_with_a_previously_detected_condition():
    bad = draft()
    retry = draft(text="Tài sản chỉ khấu trừ phần tương ứng 600 triệu [C1]. Khẳng định lỗi [C99].")
    gateway = base_gateway(
        answer=[bad, retry],
        verify=[SupportResult(checked_claims=[1], omitted_exceptions=[CONDITION]), SupportResult(checked_claims=[1])],
    )
    result = await run_tax_qa(request(), condition_deps(gateway))
    assert result["status"] == "insufficient_evidence"
    assert result["citations"] == [] and "600 triệu" not in result["answer"]
    assert result["needs_expert"] is True


async def test_checker_outage_during_condition_retry_does_not_publish_the_unresolved_conclusion():
    from app.shared.errors import LLMUnavailableError

    calls = 0

    def check(_user):
        nonlocal calls
        calls += 1
        if calls == 1:
            return verdict()
        raise LLMUnavailableError("unavailable")

    bad = draft()
    gateway = base_gateway(answer=[bad, bad.model_copy()], verify=check)
    result = await run_tax_qa(request(), condition_deps(gateway))
    assert result["status"] == "insufficient_evidence"
    assert result["citations"] == [] and "600 triệu" not in result["answer"]
    assert result["needs_expert"] is True
