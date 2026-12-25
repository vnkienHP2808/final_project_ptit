"""Metamorphic regressions for same-label quotes and per-item evidence."""

from copy import deepcopy

import pytest

from app.modules.tax_qa.domain.applicability import application_risks
from app.modules.tax_qa.domain.evidence import EvidenceBindingError, evidence_cards, validate_evidence_bindings
from app.modules.tax_qa.domain.evidence_scope import evidence_scope_risks
from app.modules.tax_qa.domain.polarity import polarity_risks, revenue_focuses
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.modules.tax_qa.workflows.statement_answer import retain_statement_evidence
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps

CORPORATE = "Doanh nghiệp ghi tên và địa chỉ trên hóa đơn theo giấy chứng nhận đăng ký doanh nghiệp."
HOUSEHOLD = "Hộ kinh doanh phải thể hiện địa chỉ cửa hàng trên hóa đơn."
STATE = {"question": "Công ty tôi cần ghi gì trên hóa đơn?", "company_context": {"business_type": "doanh nghiệp"},
         "context_chunks": [{"label": "C1", "content": CORPORATE + " " + HOUSEHOLD}]}


def answer():
    return {"answer": "Doanh nghiệp ghi tên trên hóa đơn. [C1]\n\nDoanh nghiệp ghi địa chỉ trên hóa đơn. [C1]",
            "caveats": [], "citations": [{"label": "C1", "quote": CORPORATE},
                                          {"label": "C1", "quote": HOUSEHOLD}],
            "evidence_bindings": {"claims": [[1], [2]], "caveats": []}, "confidence": 0.9}


def reordered(value):
    other = deepcopy(value)
    size = len(other["citations"])
    other["citations"].reverse()
    other["evidence_bindings"] = {surface: [[size + 1 - i for i in group] for group in groups]
                                  for surface, groups in other["evidence_bindings"].items()}
    return other


def test_same_label_claims_have_independent_verdicts_and_ignore_citation_order():
    current = answer()
    original = application_risks(STATE, current)
    assert [r.claim_id for r in original] == [2]
    assert application_risks(STATE, reordered(current)) == original
    assert evidence_cards(current)[0]["selected_quotes"][0]["quote"] == CORPORATE


def test_unassigned_citation_cannot_change_verdict():
    current = retain_statement_evidence(answer(), [1], [])
    assert application_risks(STATE, current) == []
    current["citations"].append({"label": "C1", "quote": HOUSEHOLD})
    assert application_risks(STATE, current) == []


def test_pruning_preserves_the_bad_quote_binding_instead_of_using_another_quote():
    current = retain_statement_evidence(answer(), [2], [])
    assert current["evidence_bindings"]["claims"] == [[1]]
    assert [r.claim_id for r in application_risks(STATE, current)] == [1]


@pytest.mark.parametrize("binding", [None, {}, {"claims": [], "caveats": []},
                                     {"claims": [[True], [2]], "caveats": []},
                                     {"claims": [[3], [2]], "caveats": []},
                                     {"claims": [[1, 1], [2]], "caveats": []}])
def test_invalid_binding_is_never_silently_replaced_by_a_label(binding):
    current = {**answer(), "evidence_bindings": binding}
    with pytest.raises(EvidenceBindingError):
        validate_evidence_bindings(current)


def test_bound_label_must_match_the_item_and_legacy_keeps_all_quotes():
    current = answer()
    current["citations"][0]["label"] = "C2"
    with pytest.raises(EvidenceBindingError, match="labels differ"):
        validate_evidence_bindings(current)
    legacy = answer()
    del legacy["evidence_bindings"]
    assert application_risks(STATE, legacy) == application_risks(
        STATE, {**legacy, "citations": legacy["citations"][::-1]})


def test_legacy_without_inline_labels_keeps_all_quotes_for_conservative_guard():
    legacy = {"answer": "Doanh nghiệp phải ghi địa chỉ.", "citations": answer()["citations"]}
    assert application_risks(STATE, legacy)
    assert application_risks(STATE, legacy) == application_risks(
        STATE, {**legacy, "citations": legacy["citations"][::-1]})


def test_tax_scope_does_not_borrow_another_claims_quote_of_the_same_label():
    current = answer()
    current["answer"] = "Thuế GTGT có quy định riêng. [C1]\n\nThuế TNDN có quy định riêng. [C1]"
    current["citations"] = [{"label": "C1", "quote": "Thuế TNDN có quy định riêng."},
                            {"label": "C1", "quote": "Thuế GTGT có quy định riêng."}]
    context = [{"label": "C1", "content": "Thuế GTGT có quy định riêng. Thuế TNDN có quy định riêng."}]
    risks = evidence_scope_risks(current, context)
    assert [r.item_id for r in risks] == [1, 2]
    assert evidence_scope_risks(reordered(current), context) == risks


def test_polarity_and_component_checks_ignore_unbound_same_label_quotes():
    quote = "Doanh thu bán hàng (không bao gồm doanh thu đại lý), doanh thu tài chính, thu nhập khác."
    current = {"answer": "Không bao gồm doanh thu tài chính. [C1]", "caveats": [],
               "citations": [{"label": "C1", "quote": "Một quy định riêng về phạm vi doanh thu."},
                             {"label": "C1", "quote": quote}],
               "evidence_bindings": {"claims": [[1]], "caveats": []}}
    context = [{"label": "C1", "content": current["citations"][0]["quote"] + " " + quote}]
    assert polarity_risks(current, context) == [] and revenue_focuses(current, context) == {}
    current["evidence_bindings"]["claims"] = [[2]]
    assert len(polarity_risks(current, context)) == 1
    assert revenue_focuses(current, context) == {1: ["doanh thu tài chính"]}


async def test_invalid_binding_returns_validation_feedback_and_safe_final_result():
    d = deps(base_gateway(), FakeRetrieval([]))
    current = {**STATE, "answer": {**answer(), "evidence_bindings": {}}, "retry_count": 1}
    nodes = make_nodes(d, None)
    checked = await nodes["validate_answer"](current)
    assert checked["failed_claims"] == [1, 2] and checked["citation_check"]["evidence_binding_error"]
    kept = await nodes["verify_kept"](current)
    assert kept["answer"]["insufficient_context"]
    assert d.gateway.calls == []
