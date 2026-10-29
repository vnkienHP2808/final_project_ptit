from app.modules.tax_qa.domain.evidence_scope import evidence_scope_risks
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.schemas import AnswerResult
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


def test_mixed_letter_cit_section_does_not_prove_vat_treatment():
    quote = "Khoản thu hộ không phải là doanh thu để tính thu nhập chịu thuế."
    context = [
        {"label": "C1", "content": "1. Về chính sách thuế GTGT: Quy định khác. 2. Về chính sách thuế TNDN: " + quote}
    ]
    risks = evidence_scope_risks(
        {"answer": "Khoản thu hộ không phải tính thuế GTGT [C1].", "citations": [{"label": "C1", "quote": quote}]},
        context,
    )
    assert len(risks) == 1 and "Sắc thuế" in risks[0].reason


def test_cross_tax_reference_is_not_automatically_a_mismatch():
    quote = "Chi phí thuế TNDN có chứng từ thanh toán theo quy định thuế GTGT."
    assert not evidence_scope_risks(
        {"answer": "Điều kiện chi phí thuế TNDN [C1].", "citations": [{"label": "C1", "quote": quote}]},
        [{"label": "C1", "content": quote}],
    )


def test_reviewed_letter_requires_normative_evidence_in_same_claim():
    contexts = [
        {"label": "C1", "content": "Công văn tình huống.", "reference_documents": ["CURRENT"]},
        {"label": "C2", "content": "Quy định hiện hành.", "document_number": "CURRENT"},
    ]
    answer = {"answer": "Điều kiện áp dụng [C1].", "citations": [{"label": "C1", "quote": contexts[0]["content"]}]}
    assert evidence_scope_risks(answer, contexts)
    answer["answer"] = "Điều kiện áp dụng [C1] [C2]."
    answer["citations"].append({"label": "C2", "quote": contexts[1]["content"]})
    assert not evidence_scope_risks(answer, contexts)


async def test_caveat_label_without_citation_is_rejected_before_checker():
    state = {
        "question": "Điều kiện áp dụng?",
        "intent": "tax_question",
        "context_chunks": [
            {"label": "C1", "content": "Quy định thử nghiệm đủ dài."},
            {"label": "C2", "content": "Điều kiện thử nghiệm khác."},
        ],
        "answer": {
            "answer": "Quy định thử nghiệm đủ dài [C1].",
            "citations": [{"label": "C1", "quote": "Quy định thử nghiệm đủ dài."}],
            "caveats": ["Điều kiện thử nghiệm khác [C2]."],
        },
    }
    result = await make_nodes(deps(base_gateway(), FakeRetrieval([])), None)["validate_answer"](state)
    assert result["validation_error"] and result["failed_labels"] == ["C2"]


async def test_generic_company_conclusion_cannot_borrow_household_only_rule():
    source = "Hộ kinh doanh phải thông báo địa điểm mới với cơ quan thuế."
    draft = AnswerResult(
        answer="Doanh nghiệp phải thông báo địa điểm mới với cơ quan thuế [C1].",
        citations=[{"label": "C1", "quote": source}],
        confidence=0.9,
    )
    result = await run_tax_qa(
        request("Doanh nghiệp thông báo thế nào?"),
        deps(base_gateway(answer=draft), FakeRetrieval([retrieved("a", 0.8, content=source)])),
    )
    assert result["status"] == "insufficient_evidence" and not result["citations"]


async def test_verified_caveat_keeps_its_distinct_citation_after_trimming():
    content = "Quy định thử nghiệm có căn cứ."
    context = [
        {"label": "C1", "content": content, "document_number": "A", "document_title": "A", "structure_path": "A"},
        {"label": "C2", "content": content, "document_number": "B", "document_title": "B", "structure_path": "B"},
    ]
    state = {
        "question": "Quy định?",
        "context_chunks": context,
        "answer": {
            "answer": "Quy định thử nghiệm có căn cứ [C1].",
            "caveats": ["Điều kiện có căn cứ [C2]."],
            "citations": [{"label": label, "quote": content} for label in ("C1", "C2")],
        },
    }
    result = await make_nodes(deps(base_gateway(), FakeRetrieval([])), None)["verify_kept"](state)
    assert {c["label"] for c in result["answer"]["citations"]} == {"C1", "C2"}
