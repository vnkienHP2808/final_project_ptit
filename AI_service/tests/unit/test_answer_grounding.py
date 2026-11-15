"""Grounding of the answer step: quotes must be real, passages must support the claims, clarifications and the
application date must reach the response (reproductions of the review findings on prompt v2)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.auth import Principal, require_internal_jwt
from app.bootstrap import get_idempotency_store
from app.dependencies import get_chat_service
from app.graphs.tax_qa import nodes
from app.graphs.tax_qa.citations import check_quotes, nearest_sentences, quote_in_source, source_quote_blocks_v2
from app.graphs.tax_qa.clarification import clarification_for
from app.graphs.tax_qa.graph import TaxQADeps, run_tax_qa
from app.graphs.tax_qa.nodes import NEED_INFO_ANSWER, NO_BASIS_ANSWER
from app.graphs.tax_qa.schemas import AnswerResult, SupportResult
from app.main import app
from app.services.llm_gateway import LLMUnavailableError
from tests.conftest import FakeIdempotencyStore, all_claims_supported
from tests.unit.test_tax_qa_graph import SETTINGS, FakeRetrieval, base_gateway, deps, request, retrieved

REAL_QUOTE = "Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu."
FAKE_QUOTE = "Hàng hóa xuất khẩu được miễn mọi loại thuế trong năm đầu tiên."


def answer(quote: str, label: str = "C1", confidence: float = 0.85) -> AnswerResult:
    return AnswerResult(
        answer=f"Hàng xuất khẩu áp dụng thuế suất 0% [{label}].",
        citations=[{"label": label, "quote": quote}],
        confidence=confidence,
    )


# --------------------------------------------------------------------------- 1. quote belongs to the source


def test_valid_label_with_invented_quote_is_rejected() -> None:
    context = [{"label": "C1", "content": f"Điều 3.\n{REAL_QUOTE}"}]
    assert check_quotes([{"label": "C1", "quote": REAL_QUOTE}], context).ok
    check = check_quotes([{"label": "C1", "quote": FAKE_QUOTE}], context)
    assert not check.ok and check.bad_quotes == ["C1"]


def test_quote_must_come_from_the_cited_passage_not_another_one() -> None:
    context = [
        {"label": "C1", "content": "Nội dung đoạn một về hóa đơn điện tử."},
        {"label": "C2", "content": REAL_QUOTE},
    ]
    assert check_quotes([{"label": "C1", "quote": REAL_QUOTE}], context).bad_quotes == ["C1"]


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        (REAL_QUOTE, True),
        ("  thuế suất 0%   ÁP DỤNG đối với “hàng hóa, dịch vụ xuất khẩu”. ", True),  # case, spaces, quote marks
        ("0%", False),  # too short to prove anything
        ("", False),
        ("Thuế suất 0% áp dụng ... dịch vụ xuất khẩu.", False),  # joins two excerpts: not one sentence of the source
        ("Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu...", True),  # trailing abbreviation is harmless
        ("Hàng hóa xuất khẩu bị đánh thuế 10% theo quy định hiện hành.", False),
    ],
)
def test_quote_matching_rules(quote: str, expected: bool) -> None:
    assert quote_in_source(quote, f"Điều 3.\n{REAL_QUOTE}\nKhoản 2.") is expected


def test_an_ellipsis_the_source_itself_contains_is_quoted_verbatim() -> None:
    source = ("Ghi vào bên Nợ Tài khoản 138 (nếu số liệu của kế toán lớn hơn số liệu của ngân hàng,...) "
              "hoặc ghi vào bên Có.")
    assert quote_in_source("(nếu số liệu của kế toán lớn hơn số liệu của ngân hàng,...) hoặc ghi vào bên Có", source)
    # Every choice offered to the model must pass the check that later validates it.
    assert all(quote_in_source(b, source) for b in source_quote_blocks_v2(source))
    assert not quote_in_source("Ghi vào bên Nợ Tài khoản 138 ... hoặc ghi vào bên Có.", source)


async def test_invented_quote_is_retried_with_feedback_and_a_good_retry_is_accepted() -> None:
    gateway = base_gateway(answer=[answer(FAKE_QUOTE), answer(REAL_QUOTE)])
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    calls = [c for c in gateway.calls if c["task"] == "answer"]
    assert len(calls) == 2 and "quote" in calls[1]["user"] and "C1" in calls[1]["user"]
    assert result["citations"][0]["quote"] == REAL_QUOTE
    assert result["citation_check"]["retried"] is True and result["citation_check"]["quotes_failed"] == 0


async def test_invented_quote_after_retry_is_dropped_not_shown_as_a_citation() -> None:
    gateway = base_gateway(answer=[answer(FAKE_QUOTE), answer(FAKE_QUOTE)])
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    assert result["citations"] == []
    assert "[C1]" not in result["answer"]
    assert result["confidence"] <= 0.3 and result["needs_expert"] is True
    assert any("chưa xác minh" in c for c in result["caveats"])
    assert result["citation_check"]["dropped"] == 1


# --------------------------------------------------------------------------- 1b. the source supports the claim


async def test_real_quote_that_does_not_support_the_claim_is_rejected() -> None:
    unsupported = SupportResult(
        checked_claims=[1], unsupported=[{"label": "C1", "reason": "đoạn không nêu mức thuế 10%"}]
    )
    gateway = base_gateway(verify=[unsupported, unsupported.model_copy()], answer=[answer(REAL_QUOTE)] * 2)
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    assert sum(c["task"] == "answer" for c in gateway.calls) == 2  # retried once
    retry_prompt = [c for c in gateway.calls if c["task"] == "answer"][1]["user"]
    assert "không nêu mức thuế 10%" in retry_prompt
    assert result["citations"] == [] and result["confidence"] <= 0.3
    assert result["citation_check"]["support_failed"] == 1


async def test_support_check_passing_keeps_the_citation() -> None:
    gateway = base_gateway(answer=answer(REAL_QUOTE))
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    assert [c["label"] for c in result["citations"]] == ["C1"]
    assert result["citation_check"]["support_checked"] is True
    support_call = next(c for c in gateway.calls if c["task"] == "verify")
    assert REAL_QUOTE in support_call["user"] and "Hàng xuất khẩu áp dụng" in support_call["user"]


async def test_support_checker_outage_does_not_fail_the_answer() -> None:
    def down(_user: str):
        raise LLMUnavailableError("down")

    result = await run_tax_qa(request(), deps(base_gateway(verify=down), FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert result["citations"] and result["status"] == "answered"


async def test_support_check_can_be_switched_off() -> None:
    gateway = base_gateway()
    off = TaxQADeps(
        gateway,
        FakeRetrieval([retrieved("chunk-a", 0.8)]),
        SETTINGS.model_copy(update={"verify_citation_support": False}),
    )
    await run_tax_qa(request(), off)
    assert all(c["task"] != "verify" for c in gateway.calls)


# --------------------------------------------------------------------------- 2. clarification and status


def clarification_answer(question: str | None = "Doanh nghiệp tính thuế GTGT theo phương pháp khấu trừ hay trực tiếp?"):
    return AnswerResult(
        answer="Mức thuế phụ thuộc phương pháp tính thuế.",
        citations=[],
        confidence=0.9,
        needs_clarification=True,
        missing_field="tax_method" if question else None,
        clarification_question=question,
    )


async def test_follow_up_question_reaches_the_clarification_field() -> None:
    result = await run_tax_qa(
        request("Thuế GTGT của tôi là bao nhiêu?"),
        deps(base_gateway(answer=clarification_answer()), FakeRetrieval([retrieved("chunk-a", 0.8)])),
    )
    assert result["status"] == "needs_clarification"
    assert result["clarification"] == clarification_for("tax_method")
    assert result["answer"] == NEED_INFO_ANSWER  # the model's own wording is never shown
    assert result["citations"] == [] and result["confidence"] <= 0.3 and result["needs_expert"] is False


async def test_clarification_without_a_missing_field_is_retried() -> None:
    gateway = base_gateway(answer=[clarification_answer(None), clarification_answer()])
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert sum(c["task"] == "answer" for c in gateway.calls) == 2
    assert result["clarification"]


async def test_clarification_skips_the_support_check() -> None:
    gateway = base_gateway(answer=clarification_answer())
    await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert all(c["task"] != "verify" for c in gateway.calls)


async def test_status_distinguishes_answered_insufficient_gate_out_of_scope_and_error() -> None:
    insufficient = AnswerResult(answer="Các đoạn không nêu.", confidence=0.5, insufficient_context=True)
    ok = await run_tax_qa(
        request(), deps(base_gateway(answer=answer(REAL_QUOTE)), FakeRetrieval([retrieved("a", 0.8)]))
    )
    none = await run_tax_qa(request(), deps(base_gateway(answer=insufficient), FakeRetrieval([retrieved("a", 0.8)])))
    gate = await run_tax_qa(request(), deps(base_gateway(), FakeRetrieval([retrieved("a", 0.1)])))
    assert (ok["status"], none["status"], gate["status"]) == (
        "answered",
        "insufficient_evidence",
        "insufficient_evidence",
    )
    assert gate["clarification"]  # the gate still offers a suggestion, but it is not model-driven clarification

    def boom(_user: str):
        raise LLMUnavailableError("down")

    err = await run_tax_qa(request(), deps(base_gateway(answer=boom), FakeRetrieval([retrieved("a", 0.8)])))
    assert err["status"] == "error"


# --------------------------------------------------------------------------- round 2: review of the review


async def test_failed_citation_does_not_leave_its_unsupported_conclusion_as_an_answer() -> None:
    bad = AnswerResult(
        answer="Hàng xuất khẩu chịu thuế suất 10% [C1].",
        citations=[{"label": "C1", "quote": FAKE_QUOTE}],
        confidence=0.9,
    )
    gateway = base_gateway(answer=[bad, bad.model_copy()])
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    assert "10%" not in result["answer"]
    assert result["status"] == "insufficient_evidence" and result["citations"] == []
    assert result["needs_expert"] is True and result["confidence"] <= 0.3


async def test_only_the_verified_part_of_a_partly_failed_answer_is_kept() -> None:
    two = two_passages()
    mixed = AnswerResult(
        answer="Hàng xuất khẩu áp dụng thuế suất 0% [C1]. Doanh nghiệp được hoàn thuế trong 1 ngày [C2].",
        citations=[{"label": "C1", "quote": REAL_QUOTE}, {"label": "C2", "quote": FAKE_QUOTE}],
        confidence=0.9,
    )
    gateway = base_gateway(answer=[mixed, mixed.model_copy()])
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval(two)))

    assert result["answer"] == "Hàng xuất khẩu áp dụng thuế suất 0% [C1]."
    assert [c["label"] for c in result["citations"]] == ["C1"]
    assert result["status"] == "answered" and result["needs_expert"] is True
    assert any("phần đã xác minh" in c for c in result["caveats"])


def two_passages():  # two passages, both containing the real quote
    return [retrieved("chunk-a", 0.8), retrieved("chunk-b", 0.7, "Điều 4 > Khoản 1–2")]


async def test_label_in_the_answer_that_is_not_in_the_context_is_rejected_even_if_citations_are_fine() -> None:
    sneaky = AnswerResult(
        answer="Hàng xuất khẩu áp dụng thuế suất 0% [C1]. Ngoài ra được miễn thuế 5 năm [C9].",
        citations=[{"label": "C1", "quote": REAL_QUOTE}],
        confidence=0.95,
    )
    gateway = base_gateway(
        answer=[sneaky, sneaky.model_copy()], verify=SupportResult(unsupported=[{"label": "C9", "reason": "x"}])
    )
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    assert sum(c["task"] == "answer" for c in gateway.calls) == 2  # rejected, retried
    assert "[C9]" not in result["answer"] and "miễn thuế" not in result["answer"]
    assert result["confidence"] <= 0.3


async def test_label_used_in_the_text_without_a_citation_entry_is_rejected() -> None:
    forgot = AnswerResult(answer="Thuế suất 0% [C1].", citations=[], confidence=0.9)
    gateway = base_gateway(answer=[forgot, forgot.model_copy()])
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert sum(c["task"] == "answer" for c in gateway.calls) == 2
    assert result["citations"] == [] and result["confidence"] <= 0.3


async def test_checker_outage_is_reported_and_lowers_trust() -> None:
    def down(_user: str):
        raise LLMUnavailableError("down")

    result = await run_tax_qa(request(), deps(base_gateway(verify=down), FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert any("Chưa kiểm tra được" in c for c in result["caveats"])
    assert result["confidence"] < SETTINGS.escalation_confidence and result["needs_expert"] is True
    assert result["citation_check"]["support_checked"] is False and result["citation_check"]["support_error"] is True


def test_api_response_keeps_the_citation_check_diagnosis() -> None:
    from app.api.schemas import ChatResponse

    payload = {
        "session_id": "s",
        "message_id": "m",
        "answer": "a",
        "confidence": 0.5,
        "needs_expert": False,
        "intent": "tax_question",
        "trace_id": "t",
    }
    check = {"quotes_checked": 1, "quotes_failed": 0, "support_checked": True}
    assert ChatResponse(**payload, citation_check=check).model_dump()["citation_check"] == check


async def test_clarification_flag_never_shows_the_models_own_text_or_caveats() -> None:
    smuggling = AnswerResult(
        answer="Hộ kinh doanh phải nộp thuế GTGT theo phương pháp khoán [C1].",
        citations=[],
        confidence=0.9,
        caveats=["Nên nộp trước hạn 10 ngày để tránh rủi ro."],
        needs_clarification=True,
        missing_field="revenue",
        clarification_question="Doanh thu năm của hộ là bao nhiêu?",
    )
    result = await run_tax_qa(
        request(), deps(base_gateway(answer=smuggling), FakeRetrieval([retrieved("chunk-a", 0.8)]))
    )

    assert result["answer"] == NEED_INFO_ANSWER and result["caveats"] == []
    assert result["status"] == "needs_clarification" and result["clarification"] == clarification_for("revenue")


async def test_model_authored_clarification_is_not_used_even_with_a_valid_missing_field() -> None:
    labelled = clarification_answer("Theo [C1] thuế suất là 8%, doanh thu năm của hộ là bao nhiêu?")
    gateway = base_gateway(answer=[labelled, clarification_answer()])
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert sum(c["task"] == "answer" for c in gateway.calls) == 1 and "8%" not in result["clarification"]
    assert result["clarification"] == clarification_for("tax_method")


async def test_insufficient_flag_shows_only_the_system_statement_even_for_an_unlabelled_claim() -> None:
    smuggling = AnswerResult(
        answer="Các đoạn không nêu, nhưng thuế suất chắc chắn là 8%.",
        confidence=0.9,
        caveats=["Nên hỏi cơ quan thuế trước 5 ngày."],
        insufficient_context=True,
    )
    result = await run_tax_qa(request(), deps(base_gateway(answer=smuggling), FakeRetrieval([retrieved("a", 0.8)])))
    assert result["answer"] == NO_BASIS_ANSWER and result["caveats"] == []
    assert result["status"] == "insufficient_evidence" and result["citations"] == []


# --------------------------------------------------------------------------- round 3


async def test_part_kept_after_a_failed_retry_is_support_checked_too() -> None:
    two = two_passages()
    mixed = AnswerResult(
        answer="Hàng xuất khẩu áp dụng thuế suất 0% [C1]. Doanh nghiệp được hoàn thuế trong 1 ngày [C2].",
        citations=[{"label": "C1", "quote": REAL_QUOTE}, {"label": "C2", "quote": FAKE_QUOTE}],
        confidence=0.9,
    )
    # C2's quote fails the text check on both tries, so the whole-answer support check never ran; the part kept (C1)
    # is checked for the first time in verify_kept, and the checker says C1 does not back the claim
    verdicts = SupportResult(checked_claims=[1], unsupported=[{"label": "C1", "reason": "đoạn không nêu 0%"}])
    gateway = base_gateway(answer=[mixed, mixed.model_copy()], verify=verdicts)
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval(two)))

    assert "0%" not in result["answer"] and result["citations"] == []
    assert result["status"] == "insufficient_evidence" and result["needs_expert"] is True
    assert sum(c["task"] == "verify" for c in gateway.calls) == 1


async def test_part_kept_is_dropped_when_the_checker_is_down() -> None:
    two = two_passages()
    mixed = AnswerResult(
        answer="Hàng xuất khẩu áp dụng thuế suất 0% [C1]. Doanh nghiệp được hoàn thuế trong 1 ngày [C2].",
        citations=[{"label": "C1", "quote": REAL_QUOTE}, {"label": "C2", "quote": FAKE_QUOTE}],
        confidence=0.9,
    )

    def down(_user: str):
        raise LLMUnavailableError("down")

    result = await run_tax_qa(
        request(), deps(base_gateway(answer=[mixed, mixed.model_copy()], verify=down), FakeRetrieval(two))
    )
    assert result["citations"] == [] and result["status"] == "insufficient_evidence"


async def test_caveat_that_no_passage_backs_is_removed_and_lowers_trust() -> None:
    advice = AnswerResult(
        answer="Hàng xuất khẩu áp dụng thuế suất 0% [C1].",
        citations=[{"label": "C1", "quote": REAL_QUOTE}],
        confidence=0.95,
        caveats=["Điều kiện áp dụng có trong đoạn.", "Nên thuê kế toán trưởng để tối ưu thuế."],
    )
    gateway = base_gateway(answer=advice, verify=SupportResult(checked_claims=[1], unsupported_caveats=[2]))
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    assert "Điều kiện áp dụng có trong đoạn." in result["caveats"]
    assert not any("kế toán trưởng" in c for c in result["caveats"])
    assert any("loại bỏ" in c for c in result["caveats"])
    assert result["confidence"] < SETTINGS.escalation_confidence and result["needs_expert"] is True
    assert result["citation_check"]["caveats_removed"] == 1
    checker_input = next(c for c in gateway.calls if c["task"] == "verify")["user"]
    assert "1. Điều kiện áp dụng có trong đoạn." in checker_input and "2. Nên thuê kế toán trưởng" in checker_input


# --------------------------------------------------------------------------- 3. application date


async def test_on_date_reaches_retrieval_and_the_v2_answer_prompt(monkeypatch) -> None:
    monkeypatch.setattr(nodes, "ANSWER_PROMPT_VERSION", "v2")  # v1 has no date placeholder; it is the baseline
    gateway = base_gateway(answer=answer(REAL_QUOTE))
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.8)])
    await run_tax_qa({**request(), "on_date": date(2024, 6, 30)}, deps(gateway, retrieval))

    assert retrieval.search_calls[0]["on_date"] == date(2024, 6, 30)
    assert "2024-06-30" in next(c for c in gateway.calls if c["task"] == "answer")["user"]


async def test_missing_date_defaults_to_today() -> None:
    gateway = base_gateway(answer=answer(REAL_QUOTE))
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.8)])
    await run_tax_qa(request(), deps(gateway, retrieval))
    assert retrieval.search_calls[0]["on_date"] == date.today()


class CapturingService:
    def __init__(self) -> None:
        self.args: tuple | None = None

    async def ask(self, *args, **kwargs):
        self.args = args
        return {
            "answer": "ok",
            "confidence": 0.5,
            "needs_expert": False,
            "intent": "tax_question",
            "trace_id": "t",
            "session_id": args[0],
            "message_id": "m-1",
        }


def test_chat_endpoint_forwards_as_of_date_to_the_service() -> None:
    service = CapturingService()
    app.dependency_overrides[get_chat_service] = lambda: service
    app.dependency_overrides[require_internal_jwt] = lambda: Principal(user_id="7", roles=("user",))
    app.dependency_overrides[get_idempotency_store] = lambda: FakeIdempotencyStore()
    try:
        client = TestClient(app)
        body = {"session_id": "s1", "question": "Thuế suất năm 2024?", "as_of_date": "2024-06-30"}
        response = client.post("/ai/chat", json=body, headers={"Idempotency-Key": "k1"})
        assert response.status_code == 200, response.text
        assert service.args[-1] == date(2024, 6, 30)
        assert response.json()["status"] == "answered"
        client.post(
            "/ai/chat", json={"session_id": "s1", "question": "Thuế suất?"}, headers={"Idempotency-Key": "k2"}
        )
        assert service.args[-1] is None
    finally:
        app.dependency_overrides.clear()


def test_failed_quote_feedback_offers_verbatim_sentences_of_the_cited_passage() -> None:
    chunks = [{"label": "C1", "content": f"Điều 1. Phạm vi. {REAL_QUOTE} Điều 2. Khác hoàn toàn."}]
    result = check_quotes([{"label": "C1", "quote": "hàng hóa xuất khẩu chịu thuế suất 0 phần trăm"}], chunks)
    assert result.bad_quotes == ["C1"]
    assert REAL_QUOTE in result.describe()
    assert all(quote_in_source(h, chunks[0]["content"]) for h in result.hints["C1"])


def test_nearest_sentences_prefers_word_overlap() -> None:
    source = "Mở đầu không liên quan gì cả. Thuế suất 0% áp dụng đối với hàng hóa xuất khẩu. Kết thúc điều khoản."
    assert nearest_sentences("thuế suất 0% hàng xuất khẩu", source, 1) == [
        "Thuế suất 0% áp dụng đối với hàng hóa xuất khẩu."
    ]


# --------------------------------------------------------------------------- missing-fact detector (check_missing)


JUSTIFIED_ASK = {
    "needs_clarification": True,
    "missing_field": "revenue",
    "label": "C1",
    "branches": ["dưới ngưỡng thì không chịu thuế", "trên ngưỡng thì chịu thuế"],
    "conclusion_changes": True,
}


def n_calls(gateway, task: str) -> int:
    return sum(c["task"] == task for c in gateway.calls)


DETECTOR_ON = SETTINGS.model_copy(update={"detect_missing_info": True})


async def run_with(gateway, **request_overrides) -> dict:
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.8)])
    return await run_tax_qa(
        {**request(), **request_overrides}, TaxQADeps(gateway=gateway, retrieval=retrieval, settings=DETECTOR_ON)
    )


async def test_missing_fact_asks_back_with_a_code_made_question_and_never_calls_the_answer_model() -> None:
    gateway = base_gateway(missing_info=JUSTIFIED_ASK | {"reason": "ngưỡng 01 tỷ đồng"})
    result = await run_with(gateway)
    assert result["status"] == "needs_clarification"
    assert result["clarification"] == clarification_for("revenue")
    assert result["answer"] == NEED_INFO_ANSWER and result["citations"] == []
    assert n_calls(gateway, "answer") == 0 and n_calls(gateway, "verify") == 0  # nothing to verify, nothing spent
    assert "ngưỡng 01 tỷ" not in str(result)  # the detector's reason is for logs only


async def test_complete_question_goes_on_to_the_answer() -> None:
    gateway = base_gateway()
    result = await run_with(gateway)
    assert result["status"] == "answered" and n_calls(gateway, "missing_info") == 1


async def test_detector_outage_does_not_block_the_answer() -> None:
    def down(user: str):
        raise LLMUnavailableError("down")

    gateway = base_gateway(missing_info=down)
    result = await run_with(gateway)
    assert result["status"] == "answered"  # fail open: the answer step still runs its own checks


async def test_detector_switched_off_is_not_called() -> None:
    gateway = base_gateway(missing_info=JUSTIFIED_ASK)
    assert SETTINGS.detect_missing_info is False  # the shipped default
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert result["status"] == "answered" and n_calls(gateway, "missing_info") == 0


async def test_the_same_question_is_not_asked_twice_in_a_row() -> None:
    gateway = base_gateway(missing_info=JUSTIFIED_ASK)
    history = [
        {"role": "user", "content": "Tôi mở quán cà phê hộ kinh doanh, có phải nộp thuế GTGT không?"},
        {"role": "assistant", "content": clarification_for("revenue")},
        {"role": "user", "content": "Doanh thu khoảng 800 triệu."},
    ]
    result = await run_with(gateway, history=history)
    assert result["status"] == "answered"  # the user already replied; asking again would loop


async def test_detector_is_skipped_for_system_guide_questions() -> None:
    gateway = base_gateway(
        intent={"intent": "system_action", "tax_type": None, "confidence": 0.9},
        missing_info=JUSTIFIED_ASK,
    )
    result = await run_with(gateway)
    assert n_calls(gateway, "missing_info") == 0 and result["status"] != "needs_clarification"


@pytest.mark.parametrize(
    "ask",
    [
        JUSTIFIED_ASK | {"branches": ["chỉ một kết luận"]},  # one conclusion: nothing depends on the missing fact
        JUSTIFIED_ASK | {"branches": ["Chịu thuế", " chịu  THUẾ "]},  # the same conclusion twice
        JUSTIFIED_ASK | {"label": "C9"},  # the passage it points to does not exist
        JUSTIFIED_ASK | {"label": None},
        JUSTIFIED_ASK | {"conclusion_changes": False},  # same result on every branch: asking changes nothing
        JUSTIFIED_ASK | {"missing_field": "details"},  # catch-all: the detector does not know what to ask
        JUSTIFIED_ASK | {"missing_field": None},
    ],
)
async def test_an_unjustified_request_to_ask_back_is_ignored_and_the_question_is_answered(ask: dict) -> None:
    gateway = base_gateway(missing_info=ask)
    result = await run_with(gateway)
    assert result["status"] == "answered" and n_calls(gateway, "answer") == 1


async def test_retrieval_also_searches_with_the_users_own_words() -> None:
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.8)])
    question = "Hàng xuất khẩu chịu thuế suất bao nhiêu?"
    await run_tax_qa(request(question), deps(base_gateway(), retrieval))
    assert retrieval.search_calls[0]["alt_query"] == question

    off = SETTINGS.model_copy(update={"retrieve_with_original_question": False})
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.8)])
    await run_tax_qa(request(question), TaxQADeps(base_gateway(), retrieval, off))
    assert retrieval.search_calls[0]["alt_query"] is None


# --------------------------------------------------------------------------- omitted exceptions (support checker v3)

EXCEPTION = "Trừ trường hợp hàng hóa xuất khẩu là khoáng sản chưa chế biến thì không áp dụng thuế suất 0%."
PASSAGE_WITH_EXCEPTION = f"{REAL_QUOTE} {EXCEPTION}"


def checker_reporting(omitted: list[str], times: int | None = None):
    """A support checker that supports every claim and reports `omitted` (on the first `times` calls, or always)."""
    calls = {"n": 0}

    def verdict(user: str) -> dict:
        calls["n"] += 1
        result = all_claims_supported(user)
        if times is None or calls["n"] <= times:
            result["omitted_exceptions"] = omitted
        return result

    return verdict


def omission_deps(gateway) -> TaxQADeps:
    return deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8, content=PASSAGE_WITH_EXCEPTION)]))


async def test_an_exception_left_out_of_the_answer_is_fed_back_and_the_retry_can_fix_it() -> None:
    fixed = AnswerResult(
        answer="Hàng xuất khẩu áp dụng thuế suất 0% [C1], trừ khoáng sản chưa chế biến thì không áp dụng [C1].",
        citations=[{"label": "C1", "quote": REAL_QUOTE}],
        confidence=0.85,
    )
    gateway = base_gateway(answer=[answer(REAL_QUOTE), fixed], verify=checker_reporting([EXCEPTION], times=1))
    result = await run_tax_qa(request(), omission_deps(gateway))
    answers = [c for c in gateway.calls if c["task"] == "answer"]
    assert len(answers) == 2 and "khoáng sản chưa chế biến" in answers[1]["user"]  # the exception reached the retry
    assert result["status"] == "answered" and result["needs_expert"] is False
    assert not any("chưa được thể hiện" in c for c in result["caveats"])


async def test_an_exception_still_left_out_after_the_retry_withholds_the_conclusion() -> None:
    gateway = base_gateway(answer=[answer(REAL_QUOTE), answer(REAL_QUOTE)], verify=checker_reporting([EXCEPTION]))
    result = await run_tax_qa(request(), omission_deps(gateway))
    assert sum(c["task"] == "answer" for c in gateway.calls) == 2  # one retry, no more
    assert result["status"] == "insufficient_evidence"
    assert result["citations"] == [] and "0%" not in result["answer"]
    assert result["needs_expert"] is True and result["confidence"] < SETTINGS.escalation_confidence


async def test_an_exception_the_checker_invented_is_ignored() -> None:
    invented = "Trừ trường hợp doanh nghiệp có vốn nước ngoài thì chịu thuế suất 10%."
    gateway = base_gateway(verify=checker_reporting([invented]))
    result = await run_tax_qa(request(), omission_deps(gateway))
    assert sum(c["task"] == "answer" for c in gateway.calls) == 1 and result["status"] == "answered"
    assert not any("chưa được thể hiện" in c for c in result["caveats"])


async def test_an_exception_the_answer_already_states_is_not_reported() -> None:
    stated = AnswerResult(
        answer=f"Hàng xuất khẩu áp dụng thuế suất 0% [C1]. {EXCEPTION}",
        citations=[{"label": "C1", "quote": REAL_QUOTE}],
        confidence=0.85,
    )
    gateway = base_gateway(answer=stated, verify=checker_reporting([EXCEPTION]))
    result = await run_tax_qa(request(), omission_deps(gateway))
    assert sum(c["task"] == "answer" for c in gateway.calls) == 1 and result["needs_expert"] is False


def test_current_intent_prompt_keeps_other_fields_of_law_out_of_the_tax_flow() -> None:
    from app.prompts.registry import render_prompt

    system, _ = render_prompt("intent_classify", nodes.INTENT_PROMPT_VERSION, history="(không có)", question="q")
    assert nodes.INTENT_PROMPT_VERSION == "v4"
    assert "giao thông" in system and "xử phạt vi phạm hành chính về thuế và hóa đơn" in system


async def test_a_broken_retry_cannot_restore_the_first_answer_with_an_unresolved_exception() -> None:
    broken = answer(FAKE_QUOTE)  # the retry invents a quote
    gateway = base_gateway(answer=[answer(REAL_QUOTE), broken], verify=checker_reporting([EXCEPTION], times=1))
    result = await run_tax_qa(request(), omission_deps(gateway))
    assert result["status"] == "insufficient_evidence" and result["citations"] == []
    assert "0%" not in result["answer"]
    assert result["needs_expert"] is True


async def test_an_accounting_question_about_one_tax_keeps_that_taxs_retrieval_filter() -> None:
    gateway = base_gateway(intent={"intent": "accounting_question", "tax_type": None, "confidence": 0.9})
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.8)])
    question = "Doanh thu tính thuế thu nhập doanh nghiệp của khoản đã xuất hóa đơn chưa thu tiền?"
    await run_tax_qa(request(question), deps(gateway, retrieval))
    assert retrieval.search_calls[0]["tax_types"] == ["CIT"]
