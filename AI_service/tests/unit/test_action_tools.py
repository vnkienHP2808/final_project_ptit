"""Checking what the model asked before a proposal is stored (spec 2026-11-21-agent-confirmed-actions §3.1–3.2)."""

import pytest

from app.modules.tax_qa.domain.actions import PRODUCT_KIND, PROFILE_KIND, changes
from app.modules.tax_qa.workflows.action_tools import (
    ActionArgumentError,
    evidence_of,
    product_tax_draft,
    proposed_note,
    tax_profile_draft,
)
from app.modules.tax_qa.workflows.agent_tools import TOOLS, ProposeProductTax, ProposeTaxProfile

CATEGORIES = [{"id": 3, "code": "VAT8", "rate": "8.00", "tax_type": "VAT", "treatment": "TAXABLE"},
              {"id": 4, "code": "VAT10", "rate": "10.00", "tax_type": "VAT", "treatment": "TAXABLE"},
              {"id": 6, "code": "KCT", "rate": "0", "tax_type": "VAT", "treatment": "EXEMPT"}]
SELECTED = [{"id": 12, "name": "Trà xanh 500ml"}]
ROWS = [{"id": 12, "name": "Trà xanh 500ml", "tax_category_id": 3, "rate": "8.00", "treatment": "TAXABLE",
         "tax_code": "VAT8"}]
SOURCES = [{"label": "C1", "document_number": "48/2024/QH15", "structure_path": "Điều 9"},
           {"label": "C2", "document_number": "181/2025/NĐ-CP", "structure_path": "Điều 26"}]
PROFILE = {"id": 1, "business_type": "COMPANY", "vat_method": "DIRECT", "main_industry": None}


def product(**over):
    return ProposeProductTax(**{"product_id": 12, "treatment": "TAXABLE", "rate": 10, "evidence": ["[C1]"], **over})


def profile(**over):
    return ProposeTaxProfile(**{"business_type": None, "vat_method": None, "main_industry": None, "evidence": [],
                                **over})


def test_both_tools_are_registered_with_strict_parameters():
    assert {"propose_product_tax", "propose_tax_profile"} <= set(TOOLS)
    assert TOOLS["propose_product_tax"].parameters is ProposeProductTax


def test_a_product_draft_captures_the_current_and_new_category():
    draft = product_tax_draft(product(), SELECTED, ROWS, CATEGORIES, SOURCES)
    assert draft["kind"] == PRODUCT_KIND
    assert draft["target"] == {"product_id": 12, "product_name": "Trà xanh 500ml"}
    assert draft["before"] == {"tax_category_id": 3, "label": "GTGT 8% (VAT8)"}
    assert draft["after"] == {"tax_category_id": 4, "label": "GTGT 10% (VAT10)"}
    assert draft["evidence"] == [SOURCES[0]]


def test_exempt_maps_to_the_exempt_category():
    draft = product_tax_draft(product(treatment="EXEMPT", rate=None), SELECTED, ROWS, CATEGORIES, SOURCES)
    assert draft["after"] == {"tax_category_id": 6, "label": "Không chịu thuế GTGT (KCT)"}


@pytest.mark.parametrize(("args", "selected", "rows", "message"), [
    ({"product_id": 99}, SELECTED, ROWS, "không có trong DỮ LIỆU ERP"),
    ({}, SELECTED, [], "không còn trong ERP"),
    ({"rate": 8, "treatment": "ZERO_RATED"}, SELECTED, ROWS, "không hợp"),
    ({"treatment": "EXEMPT", "rate": 5}, SELECTED, ROWS, "không hợp"),
    ({"rate": 5}, SELECTED, ROWS, "ERP chưa có loại thuế GTGT 5%"),
    ({"rate": 8}, SELECTED, ROWS, "đã đúng loại thuế"),
    ({"evidence": []}, SELECTED, ROWS, "ít nhất một căn cứ"),
    ({"evidence": ["W1"]}, SELECTED, ROWS, "web"),
    ({"evidence": ["C9"]}, SELECTED, ROWS, "không có [C9]"),
])
def test_a_product_draft_is_refused_with_a_reason_the_model_can_use(args, selected, rows, message):
    with pytest.raises(ActionArgumentError, match=message.replace("[", r"\[").replace("]", r"\]")):
        product_tax_draft(product(**args), selected, rows, CATEGORIES, SOURCES)


def test_a_profile_draft_keeps_only_changed_fields():
    draft = tax_profile_draft(profile(vat_method="DEDUCTION", business_type="COMPANY", main_industry=" Bán lẻ "),
                              PROFILE, SOURCES)
    assert draft["kind"] == PROFILE_KIND and draft["target"] == {"company_id": 1}
    assert draft["before"] == {"vat_method": "DIRECT", "main_industry": None}
    assert draft["after"] == {"vat_method": "DEDUCTION", "main_industry": "Bán lẻ"}
    assert draft["evidence"] == []


@pytest.mark.parametrize(("args", "current", "message"), [
    ({"vat_method": "DIRECT"}, PROFILE, "đã đúng"),
    ({}, PROFILE, "đã đúng"),
    ({"main_industry": "x" * 256}, PROFILE, "255"),
    ({"vat_method": "DEDUCTION"}, {}, "chưa có hồ sơ công ty"),
])
def test_a_profile_draft_is_refused_when_nothing_changes_or_input_is_bad(args, current, message):
    with pytest.raises(ActionArgumentError, match=message):
        tax_profile_draft(profile(**args), current, SOURCES)


def test_evidence_labels_are_cleaned_and_deduplicated():
    assert [e["label"] for e in evidence_of(["[C2]", "C2", " C1 "], SOURCES, required=True)] == ["C2", "C1"]


def test_a_quote_level_label_counts_as_its_passage():
    # AGENT_ACTIONS_20261122 run_v7 act_06: the model cited the sentence as the answer does ("C1:Q49", "[C1][Q49]")
    # and both proposals were refused.
    for raw in ("C1:Q49", "[C1][Q49]", "[C1] [Q2]", "C1 Q3"):
        assert [e["label"] for e in evidence_of([raw], SOURCES, required=True)] == ["C1"], raw
    with pytest.raises(ActionArgumentError):
        evidence_of(["Q49"], SOURCES, required=True)


def test_the_note_tells_the_model_nothing_changed_yet():
    note = proposed_note("A1", "Đổi loại thuế sản phẩm Trà xanh 500ml",
                         [{"label": "Loại thuế GTGT", "before": "GTGT 8% (VAT8)", "after": "GTGT 10% (VAT10)"}])
    assert note.startswith("Đã tạo đề xuất A1: Đổi loại thuế sản phẩm Trà xanh 500ml")
    assert "GTGT 8% (VAT8) → GTGT 10% (VAT10)" in note and "chưa đổi" in note


def test_the_industry_the_model_chose_is_shown_quoted_but_stored_plain():
    draft = tax_profile_draft(profile(main_industry=" Bán lẻ "), {**PROFILE, "main_industry": "Dịch vụ"}, SOURCES)
    assert draft["after"] == {"main_industry": "Bán lẻ"} and draft["before"] == {"main_industry": "Dịch vụ"}
    [change] = changes(PROFILE_KIND, draft["before"], draft["after"])
    assert (change["before"], change["after"]) == ("“Dịch vụ”", "“Bán lẻ”")
    [cleared] = changes(PROFILE_KIND, {"main_industry": "Dịch vụ"}, {"main_industry": None})
    assert cleared["after"] == "Chưa khai"  # a cleared value is not quoted
