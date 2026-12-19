"""Luồng 1 end-to-end on the LangGraph graph with a fake LLM gateway and a fake retrieval service."""

from dataclasses import replace

import pytest

from app.config import Settings
from app.graphs.tax_qa.clarification import clarification_for
from app.graphs.tax_qa.graph import TaxQADeps, run_tax_qa
from app.graphs.tax_qa.schemas import AnswerResult, ClarificationResult, IntentResult, RewriteResult
from app.prompts.registry import render_prompt
from app.services.llm_gateway import LLMUnavailableError
from app.services.retrieval import RetrievedChunk
from tests.conftest import FakeLLMGateway


def retrieved(
    chunk_id: str, score: float, path: str = "Điều 3 > Khoản 1–3", content: str | None = None
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        document_id="doc-1",
        document_number="99/2099/TT-TEST",
        document_title="Thông tư mẫu",
        structure_path=path,
        content=content
        or f"Điều 3. Thuế suất 0%\nThuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu.\nNội dung của {chunk_id}.",
        token_count=40,
        similarity=score,
        score=score,
    )


class FakeRetrieval:
    def __init__(self, candidates: list[RetrievedChunk]) -> None:
        self.candidates = candidates
        self.search_calls: list[dict] = []

    async def hybrid_search(
        self, query, keywords, tax_types=None, on_date=None, source_type="legal", top_k=None, alt_query=None
    ):
        self.search_calls.append(
            {
                "alt_query": alt_query,
                "query": query,
                "keywords": keywords,
                "tax_types": tax_types,
                "source_type": source_type,
                "on_date": on_date,
            }
        )
        return list(self.candidates)

    async def rerank(self, query, candidates, top_k=None):
        return sorted(candidates, key=lambda c: c.score, reverse=True)[: top_k or 5]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        return [replace(c) for c in chunks]


SETTINGS = Settings(_env_file=None, relevance_threshold=0.35, escalation_confidence=0.6)


def deps(gateway: FakeLLMGateway, retrieval: FakeRetrieval) -> TaxQADeps:
    return TaxQADeps(gateway=gateway, retrieval=retrieval, settings=SETTINGS)


def base_gateway(**overrides) -> FakeLLMGateway:
    responses = {
        "intent": IntentResult(intent="tax_question", tax_type="VAT", confidence=0.95),
        "rewrite": RewriteResult(query="thuế suất 0% hàng xuất khẩu", keywords=["thuế suất", "xuất khẩu"]),
        "answer": AnswerResult(
            answer="Hàng hóa xuất khẩu áp dụng thuế suất 0% [C1].",
            citations=[{"label": "C1", "quote": "Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu."}],
            confidence=0.85,
            caveats=[],
        ),
        "clarify": ClarificationResult(missing_field="product"),
    }
    responses.update(overrides)
    return FakeLLMGateway(responses)


def request(question: str = "Hàng xuất khẩu chịu thuế suất bao nhiêu?") -> dict:
    return {
        "session_id": "s-1",
        "question": question,
        "company_context": {"business_type": "Công ty TNHH", "tax_method": "khấu trừ", "industry": "thương mại"},
        "history": [],
    }


async def test_tax_question_returns_answer_with_resolved_citation() -> None:
    gateway = base_gateway()
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.8), retrieved("chunk-b", 0.5, "Điều 4 > Khoản 1–2")])

    result = await run_tax_qa(request(), deps(gateway, retrieval))

    assert result["intent"] == "tax_question"
    assert result["answer"].startswith("Hàng hóa xuất khẩu")
    assert result["citations"] == [
        {
            "chunk_id": "chunk-a",
            "document_number": "99/2099/TT-TEST",
            "structure_path": "Điều 3 > Khoản 1–3",
            "quote": "Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu.",
            "label": "C1",
        }
    ]
    assert result["confidence"] == 0.85
    assert result["needs_expert"] is False
    assert retrieval.search_calls[0]["tax_types"] == ["VAT"]
    assert retrieval.search_calls[0]["source_type"] == "legal"
    answer_prompt = next(c for c in gateway.calls if c["task"] == "answer")["user"]
    assert "[C1]" in answer_prompt and "99/2099/TT-TEST" in answer_prompt and "khấu trừ" in answer_prompt


async def test_out_of_scope_is_refused_without_retrieval() -> None:
    gateway = base_gateway(intent=IntentResult(intent="out_of_scope", tax_type=None, confidence=0.9))
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.9)])

    result = await run_tax_qa(request("Hôm nay trời có mưa không?"), deps(gateway, retrieval))

    assert result["intent"] == "out_of_scope"
    assert result["citations"] == []
    assert retrieval.search_calls == []
    assert all(call["task"] != "answer" for call in gateway.calls)


async def test_low_relevance_asks_for_clarification_instead_of_answering() -> None:
    gateway = base_gateway()
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.2)])

    result = await run_tax_qa(request(), deps(gateway, retrieval))

    assert result["clarification"] == clarification_for("product")
    assert result["citations"] == [] and result["confidence"] == 0.0
    assert all(call["task"] != "answer" for call in gateway.calls)


async def test_no_candidates_asks_for_clarification() -> None:
    result = await run_tax_qa(request(), deps(base_gateway(), FakeRetrieval([])))
    assert result["clarification"]


@pytest.mark.parametrize("field", ["details", "business_type", "industry"])
async def test_missing_sources_do_not_start_a_generic_or_already_answered_clarification(field):
    gateway = base_gateway(clarify=ClarificationResult(missing_field=field))
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([])))
    assert result["status"] == "insufficient_evidence"
    assert result["clarification"] is None and not result["citations"]
    assert not any(call["task"] == "answer" for call in gateway.calls)


async def test_invalid_citation_is_retried_once_with_feedback() -> None:
    bad = AnswerResult(answer="Trả lời [C9].", citations=[{"label": "C9", "quote": "x"}], confidence=0.9, caveats=[])
    good = AnswerResult(
        answer="Trả lời [C1].",
        citations=[{"label": "C1", "quote": "Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu."}],
        confidence=0.8,
        caveats=[],
    )
    gateway = base_gateway(answer=[bad, good])

    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    answer_calls = [c for c in gateway.calls if c["task"] == "answer"]
    assert len(answer_calls) == 2
    assert "C9" in answer_calls[1]["user"]  # the retry explains what was wrong
    assert result["citations"][0]["chunk_id"] == "chunk-a"
    assert result["confidence"] == 0.8


async def test_citations_still_invalid_after_retry_lower_confidence() -> None:
    bad = AnswerResult(answer="Trả lời.", citations=[{"label": "C7", "quote": "x"}], confidence=0.9, caveats=[])
    gateway = base_gateway(answer=[bad, bad.model_copy()])

    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))

    assert result["citations"] == []
    assert result["confidence"] <= 0.3
    assert result["needs_expert"] is True
    assert any("chưa xác minh" in caveat for caveat in result["caveats"])


async def test_risky_topic_is_escalated_even_with_high_confidence() -> None:
    gateway = base_gateway()
    result = await run_tax_qa(
        request("Doanh nghiệp có được hoàn thuế GTGT hàng xuất khẩu không?"),
        deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])),
    )
    assert result["needs_expert"] is True


async def test_insufficient_context_answer_is_not_escalated_and_has_low_confidence() -> None:
    refusal = AnswerResult(
        answer="Các văn bản hiện có không đủ căn cứ để trả lời.",
        citations=[],
        confidence=0.7,
        caveats=[],
        insufficient_context=True,
    )
    result = await run_tax_qa(request(), deps(base_gateway(answer=refusal), FakeRetrieval([retrieved("a", 0.8)])))
    assert result["citations"] == []
    assert result["confidence"] <= 0.3
    assert result["needs_expert"] is False


async def test_system_action_searches_user_guide_source() -> None:
    gateway = base_gateway(
        intent=IntentResult(intent="system_action", tax_type=None, confidence=0.9),
        answer=AnswerResult(
            answer="Vào Thuế > Bảng kê > Xuất Excel [C1].",
            citations=[{"label": "C1", "quote": "Vào Thuế > Bảng kê > Xuất Excel"}],
            confidence=0.9,
            caveats=[],
        ),
    )
    retrieval = FakeRetrieval(
        [retrieved("guide-1", 0.7, "Toàn văn", content="Hướng dẫn: Vào Thuế > Bảng kê > Xuất Excel để tải bảng kê.")]
    )

    result = await run_tax_qa(request("Làm sao xuất bảng kê bán ra?"), deps(gateway, retrieval))

    assert retrieval.search_calls[0]["source_type"] == "user_guide"
    assert retrieval.search_calls[0]["tax_types"] is None
    assert result["intent"] == "system_action"
    assert result["needs_expert"] is False


async def test_router_outage_returns_an_error_without_guessing_intent() -> None:
    gateway = base_gateway(intent=_raise(LLMUnavailableError("down")))
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert result["status"] == "error" and result["error_code"] == "router_unavailable"
    assert not result["citations"]
    assert [call["task"] for call in gateway.calls] == ["intent"]


async def test_answer_llm_unavailable_returns_safe_message() -> None:
    gateway = base_gateway(answer=_raise(LLMUnavailableError("down")))
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("chunk-a", 0.8)])))
    assert result["citations"] == []
    assert result["confidence"] == 0.0
    assert "không thể" in result["answer"].lower()


def test_prompt_registry_renders_variables_and_rejects_missing_ones() -> None:
    system, user = render_prompt("clarify_question", "v1", question="Q?", snippets="(trống)")
    assert "Q?" in user and system
    with pytest.raises(KeyError):
        render_prompt("clarify_question", "v1", question="Q?")


def _raise(error: Exception):
    def responder(_user: str):
        raise error

    return responder


async def test_a_tax_outside_the_served_scope_is_refused_without_retrieval_or_web() -> None:
    # 23/11: only the taxes of a selling business; non-agricultural land tax and the like are classified OTHER.
    from app.modules.tax_qa.workflows.nodes import UNLISTED_TAX_ANSWER
    gateway = base_gateway(intent=IntentResult(intent="tax_question", tax_type="OTHER", confidence=0.8))
    retrieval = FakeRetrieval([retrieved("chunk-a", 0.9)])
    result = await run_tax_qa(request("Thuế sử dụng đất phi nông nghiệp của kho thuê tính thế nào?"),
                              deps(gateway, retrieval))
    assert result["status"] == "out_of_scope" and result["answer"] == UNLISTED_TAX_ANSWER
    assert "kho văn bản của em chưa đủ" in result["answer"]  # says what is missing, not only that it is out of scope
    assert "thuế giá trị gia tăng" in result["answer"] and retrieval.search_calls == []
    assert all(call["task"] != "answer" for call in gateway.calls)

    off = TaxQADeps(gateway=base_gateway(intent=IntentResult(intent="tax_question", tax_type="OTHER",
                                                             confidence=0.8)),
                    retrieval=FakeRetrieval([retrieved("chunk-a", 0.9)]),
                    settings=SETTINGS.model_copy(update={"tax_qa_block_unlisted_tax": False}))
    assert (await run_tax_qa(request("Thuế sử dụng đất phi nông nghiệp?"), off))["status"] != "out_of_scope"
