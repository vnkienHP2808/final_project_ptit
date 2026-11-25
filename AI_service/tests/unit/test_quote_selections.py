"""Source selection prevents transcription errors without bypassing grounding."""

import pytest

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import check_quotes, resolve_quote_selections, source_quote_choices
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.common import resolve_citations
from app.modules.tax_qa.workflows.nodes.generation import make_nodes
from app.modules.tax_qa.workflows.schemas import AnswerResult, SupportResult
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved

CONTEXTS = [{
    "label": "C1", "content": "Ngoại lệ:\nChỉ áp dụng cho hàng hóa đủ điều kiện của quy định này.",
    "document_number": "TEST", "structure_path": "Điều 1", "document_title": "Nguồn thử",
}]


def test_source_selection_preserves_short_exception_heading_and_copies_original():
    assert source_quote_choices(CONTEXTS[0]["content"])[0] == "Ngoại lệ:"
    answer = {"answer": "Áp dụng có điều kiện [C1].", "citations": [
        {"label": "C1", "quote_index": 2, "quote": "Model tự diễn đạt lại nội dung."}
    ]}
    resolved = resolve_quote_selections(answer, CONTEXTS)
    assert resolved["citations"] == [{"label": "C1", "quote": source_quote_choices(CONTEXTS[0]["content"])[1]}]
    assert answer["citations"][0]["quote_index"] == 2  # no mutation
    assert check_quotes(resolved["citations"], CONTEXTS).ok


@pytest.mark.parametrize("label,index", [("C1", 0), ("C1", 99), ("C9", 1), ("C1", True), ("C1", "2")])
def test_invalid_selection_never_falls_back_to_model_quote(label, index):
    resolved = resolve_quote_selections({"citations": [{
        "label": label, "quote_index": index, "quote": CONTEXTS[0]["content"]
    }]}, CONTEXTS)
    assert resolved["citations"][0]["quote"] == ""
    assert not check_quotes(resolved["citations"], CONTEXTS).ok


def test_legacy_literal_quotes_remain_compatible():
    answer = {"citations": [{"label": "C1", "quote": CONTEXTS[0]["content"], "quote_index": None}]}
    assert check_quotes(resolve_quote_selections(answer, CONTEXTS)["citations"], CONTEXTS).ok


async def test_generation_renders_same_numbering_and_resolves_before_validation():
    answer = AnswerResult(answer="Có điều kiện [C1].", citations=[{"label": "C1", "quote_index": 2}], confidence=0.9)
    workflow_deps = deps(base_gateway(answer=answer), FakeRetrieval([]))
    workflow_deps.prompts = PromptVersions(answer="v6")
    result = await make_nodes(workflow_deps, None)["generate_with_citation"]({
        "session_id": "s", "question": "Điều kiện áp dụng?", "context_chunks": CONTEXTS,
    })
    assert "[Q1] Ngoại lệ:\n[Q2] Chỉ áp dụng" in workflow_deps.gateway.calls[0]["user"]
    assert result["answer"]["citations"][0]["quote"] == source_quote_choices(CONTEXTS[0]["content"])[1]
    assert check_quotes(result["answer"]["citations"], CONTEXTS).ok


async def test_real_selected_quote_does_not_bypass_semantic_verification():
    source = "Hàng hóa đủ điều kiện được áp dụng mức thuế suất theo quy định."
    answer = AnswerResult(
        answer="Mọi hàng hóa đều được miễn thuế [C1].",
        citations=[{"label": "C1", "quote_index": 1}], confidence=0.99,
    )
    unsupported = SupportResult(checked_claims=[1], unsupported_claims=[1])
    gateway = base_gateway(answer=answer, verify=unsupported)
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([retrieved("a", 0.8, content=source)])))
    assert result["status"] == "insufficient_evidence" and not result["citations"]
    assert result["citation_check"]["quotes_failed"] == 0
    assert result["citation_check"]["claims_failed"] == 1


def test_multiple_selected_sentences_from_same_passage_all_reach_api_citations():
    quotes = ["Nghiệp vụ phát sinh phải lập chứng từ kế toán.", "Sổ kế toán được lưu theo quy định."]
    context = [{**CONTEXTS[0], "chunk_id": "source-id"}]
    answer = {"citations": [
        {"label": "C1", "quote": quotes[0]}, {"label": "C1", "quote": quotes[1]},
        {"label": "C1", "quote": quotes[0]},
    ]}
    result = resolve_citations(answer, context)
    assert [c["quote"] for c in result] == quotes  # only identical quotes deduplicated
    assert all(c["chunk_id"] == "source-id" for c in result)
