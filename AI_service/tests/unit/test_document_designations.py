from copy import deepcopy

import pytest

from app.modules.tax_qa.domain.document_designations import canonical_document_designations
from app.modules.tax_qa.domain.evidence_scope import evidence_scope_risks
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult, render_statement_answer

NUMBER = "19/VBHN-BTC"


@pytest.mark.parametrize("name", ["Nghị định", "Thông tư số", "Luật", "Quyết định", "Công văn"])
def test_bound_vbhn_is_named_as_consolidated_document(name):
    text = f"Theo Điều 11 {name} {NUMBER}, đối chiếu kỳ doanh thu."
    assert canonical_document_designations(text, [NUMBER]) == (
        f"Theo Điều 11 Văn bản hợp nhất {NUMBER}, đối chiếu kỳ doanh thu.")


@pytest.mark.parametrize("text", [
    "Nghị định 320/2025/NĐ-CP được hợp nhất tại 19/VBHN-BTC.",
    "Theo Văn bản hợp nhất 19/VBHN-BTC, đối chiếu Điều 11.",
    "Đây không phải Nghị định 19/VBHN-BTC.",
    "Không gọi là Nghị định 19/VBHN-BTC.",
    "Nghị định 19/VBHN-BTC-OTHER.",
])
def test_original_references_negation_and_different_identifiers_are_unchanged(text):
    assert canonical_document_designations(text, [NUMBER]) == text


def test_renderer_changes_only_bound_designation_before_verification_preserving_quotes_and_bindings():
    quote = "Câu nguồn nhắc Nghị định 320/2025/NĐ-CP."
    contexts = [{"label": "C1", "document_number": NUMBER, "document_title": "Văn bản hợp nhất",
                 "structure_path": "Điều 11", "content": quote, "quote_choices": [quote]},
                {"label": "C2", "document_number": "113/VBHN-VPQH", "content": quote}]
    snapshot = deepcopy(contexts)
    result = StatementAnswerResult.model_validate({
        "statements": [{"text": "Theo Nghị định 19/VBHN-BTC và Luật 113/VBHN-VPQH, đối chiếu kỳ doanh thu.",
                        "evidence": [{"label": "C1", "quote_index": 1}]}],
        "caveats": [{"text": "Tham khảo Thông tư 19/VBHN-BTC.",
                     "evidence": [{"label": "C1", "quote_index": 1}]}], "confidence": .8})
    original = result.model_dump()
    rendered = render_statement_answer(result, contexts)
    assert "Văn bản hợp nhất 19/VBHN-BTC" in rendered["answer"]
    assert "Luật 113/VBHN-VPQH" in rendered["answer"]  # Not bound to this claim: never guess.
    assert "Văn bản hợp nhất" in rendered["caveats"][0]
    assert rendered["citations"][0]["quote"] == quote
    assert rendered["evidence_bindings"] == {"claims": [[1]], "caveats": [[1]]}
    assert contexts == snapshot and result.model_dump() == original


def test_legacy_guard_rejects_wrong_type_and_accepts_fixed_or_negated_type():
    context = [{"label": "C1", "document_number": NUMBER, "content": "Quy định."}]
    base = {"citations": [{"label": "C1", "quote": "Quy định."}]}
    bad = {**base, "answer": "Theo Nghị định 19/VBHN-BTC. [C1]"}
    risks = evidence_scope_risks(bad, context)
    assert len(risks) == 1 and "Sai tên loại văn bản" in risks[0].reason
    for text in ["Theo Văn bản hợp nhất 19/VBHN-BTC. [C1]", "Đây không phải Nghị định 19/VBHN-BTC. [C1]"]:
        assert evidence_scope_risks({**base, "answer": text}, context) == []
