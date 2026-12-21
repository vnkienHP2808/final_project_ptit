"""Luồng 2 domain (spec 2026-11-19-tax-alert-scan): rule layer, model-verdict check, severity, fingerprint, summary."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.modules.tax_alert.domain.rules import (
    FeedbackState,
    ProductClass,
    ProductVerdict,
    alert_severity,
    check_class,
    check_verdict,
    fingerprint,
    list_claim,
    matching_tax_category,
    rule_verdict,
    scan_summary,
)

T0 = datetime(2026, 11, 1, tzinfo=UTC)
T1 = datetime(2026, 11, 10, tzinfo=UTC)


def product(**overrides):
    base = {"id": 7, "name": "Nước suối 500ml", "description": "", "category_id": 3, "category": "Đồ uống",
            "tax_category_id": 27, "rate": Decimal("8.00"), "tax_type": "VAT", "treatment": "TAXABLE",
            "updated_at": T0}
    return {**base, **overrides}


SOURCES = {"C1": ["Mức thuế suất 10% áp dụng đối với hàng hóa, dịch vụ không quy định tại khoản 1 và khoản 2.",
                  "Mức thuế suất 5% áp dụng đối với nước sạch phục vụ sản xuất và sinh hoạt."],
           "C2": ["Giảm thuế giá trị gia tăng đối với các nhóm hàng hóa, dịch vụ đang áp dụng mức thuế suất 10%."]}


@pytest.mark.parametrize(("treatment", "rate"), [("TAXABLE", "5"), ("TAXABLE", "8"), ("TAXABLE", "10"),
                                                 ("ZERO_RATED", "0"), ("EXEMPT", "0"), ("NOT_SUBJECT", "0")])
def test_a_rate_inside_the_value_domain_goes_to_the_model(treatment, rate):
    assert rule_verdict(product(treatment=treatment, rate=Decimal(rate)), None, []).kind == "undecided"


def test_an_unclassified_tax_category_is_a_medium_alert_without_a_suggestion():
    verdict = rule_verdict(product(treatment="UNCLASSIFIED", rate=Decimal("8")), None, [])
    assert (verdict.kind, verdict.severity, verdict.suggested_rate, verdict.rule_code) == (
        "alert", "medium", None, "unclassified")


@pytest.mark.parametrize(("treatment", "rate"), [("TAXABLE", "7"), ("TAXABLE", "0"), ("ZERO_RATED", "5")])
def test_a_rate_outside_the_value_domain_is_a_high_alert(treatment, rate):
    verdict = rule_verdict(product(treatment=treatment, rate=Decimal(rate)), None, [])
    assert (verdict.kind, verdict.severity, verdict.rule_code) == ("alert", "high", "value_domain")


def test_a_vat_rule_does_not_judge_another_tax_type():
    assert rule_verdict(product(tax_type="EXCISE", rate=Decimal("65")), None, []).kind == "ok"


def test_a_product_the_accountant_confirmed_and_did_not_change_since_is_ok():
    confirmed = FeedbackState(action="confirm", product_updated_at=T0)
    assert rule_verdict(product(), confirmed, []).kind == "ok"
    assert rule_verdict(product(updated_at=T1), confirmed, []).kind == "undecided"  # changed since: ask again
    dismissed = FeedbackState(action="dismiss", product_updated_at=T0)
    assert rule_verdict(product(), dismissed, []).kind == "ok"  # dismissed for this version of the product


def test_a_category_mapping_decides_before_the_model():
    mapping = [{"category_id": 3, "allowed_rates": [10.0], "legal_document_id": "d1"}]
    verdict = rule_verdict(product(), None, mapping)
    assert (verdict.kind, verdict.suggested_rate, verdict.rule_code) == ("alert", Decimal("10"), "category_mapping")
    assert rule_verdict(product(rate=Decimal("10")), None, mapping).kind == "ok"
    assert rule_verdict(product(category_id=4), None, mapping).kind == "undecided"


def verdict(**overrides):
    base = {"product_id": 7, "verdict": "mismatch", "suggested_rate": 10, "suggested_treatment": "TAXABLE",
            "basis": [{"label": "C1", "quote_index": 1}], "reasoning": "Không thuộc nhóm 5%."}
    return ProductVerdict.model_validate({**base, **overrides})


def test_a_mismatch_with_a_real_quote_and_a_rate_in_the_domain_stands():
    checked = check_verdict(verdict(), product(), SOURCES)
    assert checked.verdict == "mismatch" and checked.quotes == [("C1", SOURCES["C1"][0])]


@pytest.mark.parametrize(("overrides", "why"), [
    ({"basis": [{"label": "C9", "quote_index": 1}]}, "citation_not_in_sources"),
    ({"basis": [{"label": "C1", "quote_index": 5}]}, "citation_not_in_sources"),
    ({"basis": []}, "no_basis"),
    ({"suggested_rate": 7}, "rate_outside_domain"),
    ({"suggested_rate": 8}, "same_as_current"),
    ({"suggested_rate": None, "suggested_treatment": None}, "no_suggestion"),
])
def test_a_mismatch_code_cannot_verify_becomes_unsure(overrides, why):
    checked = check_verdict(verdict(**overrides), product(), SOURCES)
    assert checked.verdict == "unsure" and checked.reason == why


def test_ok_and_unsure_pass_through():
    assert check_verdict(verdict(verdict="ok", basis=[]), product(), SOURCES).verdict == "ok"
    assert check_verdict(verdict(verdict="unsure", basis=[]), product(), SOURCES).verdict == "unsure"


@pytest.mark.parametrize(("current", "suggested", "sold", "expected"), [
    (("TAXABLE", "8"), ("TAXABLE", "10"), True, "high"),     # declared less than is due, sold: arrears and a fine
    (("TAXABLE", "8"), ("TAXABLE", "10"), False, "medium"),  # declared less, not sold lately
    (("TAXABLE", "10"), ("TAXABLE", "8"), True, "low"),      # declared more: only the buyer is overcharged
    (("TAXABLE", "10"), ("TAXABLE", "5"), True, "low"),
    (("TAXABLE", "8"), ("EXEMPT", "0"), True, "low"),
    (("EXEMPT", "0"), ("TAXABLE", "5"), True, "high"),
    (("ZERO_RATED", "0"), ("EXEMPT", "0"), True, "medium"),  # same tax, other treatment
    (("TAXABLE", "8"), (None, None), True, "medium")])
def test_severity_is_what_the_error_costs(current, suggested, sold, expected):
    def rate(value):
        return None if value is None else Decimal(value)
    assert alert_severity(current[0], rate(current[1]), suggested[0], rate(suggested[1]), sold) == expected


def test_the_fingerprint_changes_with_the_product_or_the_suggestion_only():
    one = fingerprint(product(), Decimal("10"), "TAXABLE", "114/VBHN-VPQH")
    assert one == fingerprint(product(updated_at=T1), Decimal("10.0"), "TAXABLE", "114/VBHN-VPQH")
    assert one != fingerprint(product(name="Nước khoáng 500ml"), Decimal("10"), "TAXABLE", "114/VBHN-VPQH")
    assert one != fingerprint(product(), Decimal("5"), "TAXABLE", "114/VBHN-VPQH")
    assert len(one) == 64


def test_the_tax_category_to_apply_is_the_one_with_that_rate_and_treatment():
    categories = [{"id": 3, "rate": Decimal("8"), "treatment": "UNCLASSIFIED", "tax_type": "VAT"},
                  {"id": 27, "rate": Decimal("8"), "treatment": "TAXABLE", "tax_type": "VAT"},
                  {"id": 28, "rate": Decimal("10"), "treatment": "TAXABLE", "tax_type": "VAT"}]
    assert matching_tax_category(categories, Decimal("10"), "TAXABLE") == 28
    assert matching_tax_category(categories, Decimal("8"), "TAXABLE") == 27
    assert matching_tax_category(categories, Decimal("5"), "TAXABLE") is None


def test_the_summary_counts_by_severity_and_category():
    text = scan_summary(scanned=12, alerts=[{"severity": "high", "category": "Đồ uống"},
                                            {"severity": "medium", "category": "Đồ uống"},
                                            {"severity": "medium", "category": "Bánh kẹo"}], unsure=2)
    assert "12 sản phẩm" in text and "3 cảnh báo" in text and "1 mức cao" in text and "2 mức trung bình" in text
    assert "Đồ uống (2)" in text and "Bánh kẹo (1)" in text and "2 sản phẩm" in text
    assert scan_summary(scanned=5, alerts=[], unsure=0).startswith("Đã quét 5 sản phẩm: không có cảnh báo")


def klass(group, excluded=None, basis=(("C1", 1),)):
    return ProductClass(product_id=7, group=group, excluded_from_reduction=excluded,
                        basis=[{"label": label, "quote_index": q} for label, q in basis], reasoning="r")


@pytest.mark.parametrize(("cls", "reduction", "current", "expected"), [
    (klass("rate_10", False), True, "8", ("ok", None)),           # reduced 10% -> 8%, as declared
    (klass("rate_10", True), True, "10", ("ok", None)),           # excluded from the reduction: stays 10%
    (klass("rate_10", True), True, "8", ("mismatch", Decimal(10))),
    (klass("rate_10", False), True, "10", ("mismatch", Decimal(8))),
    (klass("rate_10", None), True, "8", ("unsure", None)),        # exclusion not known: no guess
    (klass("rate_10", False), False, "8", ("mismatch", Decimal(10))),  # no reduction in force on the scan date
    (klass("rate_5"), True, "5", ("ok", None)),                   # 5% goods are not reduced
    (klass("rate_5"), True, "8", ("mismatch", Decimal(5))),
])
def test_code_turns_the_class_into_the_rate_due(cls, reduction, current, expected):
    checked = check_class(cls, product(rate=Decimal(current)), SOURCES, reduction)
    assert (checked.verdict, checked.suggested_rate) == expected


def test_a_class_without_a_real_quote_or_unsure_raises_nothing():
    unknown_quote = klass("rate_5", basis=(("C9", 1),))
    assert check_class(unknown_quote, product(), SOURCES, True).reason == "citation_not_in_sources"
    assert check_class(klass("unsure"), product(), SOURCES, True).verdict == "unsure"
    assert check_class(klass("rate_10", None), product(), SOURCES, True).reason == "reduction_unknown"


@pytest.mark.parametrize(("treatment", "current"), [("TAXABLE", "5"), ("ZERO_RATED", "0"), ("EXEMPT", "0")])
def test_being_in_no_list_does_not_take_a_product_off_its_list_rate(treatment, current):
    checked = check_class(klass("rate_10", False), product(treatment=treatment, rate=Decimal(current)), SOURCES, True)
    assert (checked.verdict, checked.reason) == ("unsure", "absence_only")


def test_only_a_class_that_rests_on_a_list_sentence_is_read_again():
    assert list_claim(klass("rate_5")) == "nhóm thuế suất 5%"
    assert list_claim(klass("not_subject")) == "không thuộc diện chịu thuế GTGT"
    assert list_claim(klass("rate_10", True)) == "nhóm hàng không được giảm thuế GTGT"
    assert list_claim(klass("rate_10", False)) is None and list_claim(klass("rate_10", None)) is None


def test_not_subject_matches_either_untaxed_treatment():
    assert check_class(klass("not_subject"), product(treatment="NOT_SUBJECT", rate=Decimal(0)), SOURCES, True
                       ).verdict == "ok"
    checked = check_class(klass("not_subject"), product(), SOURCES, True)
    assert (checked.verdict, checked.suggested_treatment) == ("mismatch", "EXEMPT")
