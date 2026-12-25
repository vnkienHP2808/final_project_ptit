"""Luồng 2 domain (spec 2026-11-19-tax-alert-scan §3): the rule layer that decides before any model call, the code check
of a model verdict, severity, the alert fingerprint and the scan summary. Pure functions: no I/O, no model."""

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.tax_categories import TAXED_RATES as TAXED_RATES
from app.shared.tax_categories import matching_tax_category as matching_tax_category

UNTAXED = {"EXEMPT", "NOT_SUBJECT"}
SUGGESTABLE = ("TAXABLE", "ZERO_RATED", "EXEMPT")
GAP_FOR_HIGH = Decimal(5)  # percentage points (Kien_truc_luong_AI §4.4.5)
SEVERITY_NAMES = {"high": "mức cao", "medium": "mức trung bình", "low": "mức thấp"}


@dataclass(frozen=True)
class FeedbackState:
    """The accountant's latest answer on the product, and the product version it answered."""
    action: str  # confirm | dismiss | override
    product_updated_at: datetime | None


@dataclass(frozen=True)
class RuleVerdict:
    kind: Literal["ok", "alert", "undecided"]
    rule_code: str | None = None
    severity: str | None = None
    suggested_rate: Decimal | None = None
    suggested_treatment: str | None = None
    reasoning: str | None = None
    legal_document_id: str | None = None


def in_domain(treatment: str | None, rate: Decimal | None) -> bool:
    if treatment in UNTAXED:
        return True
    return rate is not None and Decimal(rate) in TAXED_RATES.get(treatment or "", set())


def rule_verdict(product: dict, feedback: FeedbackState | None, mappings: list[dict]) -> RuleVerdict:
    """§3.1, in order: what the accountant already answered for this version of the product, the value domain, a
    category mapping; anything else goes to the model."""
    if product.get("tax_type") != "VAT":
        return RuleVerdict("ok", "other_tax_type")
    if feedback is not None and feedback.product_updated_at == product.get("updated_at"):
        return RuleVerdict("ok", "confirmed")
    treatment, rate = product.get("treatment"), product.get("rate")
    if treatment == "UNCLASSIFIED":
        return RuleVerdict("alert", "unclassified", "medium",
                           reasoning="Sản phẩm gắn loại thuế chưa phân loại; cần chọn thuế suất GTGT.")
    if not in_domain(treatment, rate):
        return RuleVerdict("alert", "value_domain", "high",
                           reasoning=f"Mức {rate}% với cách tính {treatment} không phải thuế suất GTGT hợp lệ.")
    for mapping in mappings:  # tax_rules rows of type category_mapping, in priority order
        if mapping.get("category_id") != product.get("category_id"):
            continue
        allowed = {Decimal(str(r)) for r in mapping.get("allowed_rates") or []}
        if Decimal(rate or 0) in allowed:
            return RuleVerdict("ok", "category_mapping")
        suggested = next(iter(allowed)) if len(allowed) == 1 else None
        return RuleVerdict("alert", "category_mapping", None, suggested,
                           None if suggested is None else ("TAXABLE" if suggested else "ZERO_RATED"),
                           "Nhóm hàng có thuế suất xác định trong bảng luật của kế toán.",
                           mapping.get("legal_document_id"))
    return RuleVerdict("undecided")


class BasisRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(description="Nhãn đoạn NGUỒN, dạng C#.")
    quote_index: int = Field(description="Số thứ tự câu [Q#] trong đoạn đó.")


class ProductVerdict(BaseModel):
    """The model's verdict on one product (prompt tax_alert_evaluate)."""
    model_config = ConfigDict(extra="forbid")
    product_id: int
    verdict: Literal["ok", "mismatch", "unsure"]
    suggested_rate: float | None = Field(description="Thuế suất GTGT đúng (%), khi verdict = mismatch.")
    suggested_treatment: Literal["TAXABLE", "ZERO_RATED", "EXEMPT"] | None
    basis: list[BasisRef] = Field(description="Các câu nguồn quyết định thuế suất đúng.")
    reasoning: str = Field(description="Tối đa 2 câu: sản phẩm thuộc nhóm nào trong câu nguồn.")


class ProductVerdicts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdicts: list[ProductVerdict]


@dataclass(frozen=True)
class CheckedVerdict:
    verdict: Literal["ok", "mismatch", "unsure"]
    reason: str | None = None
    suggested_rate: Decimal | None = None
    suggested_treatment: str | None = None
    quotes: list[tuple[str, str]] | None = None


def check_verdict(verdict: ProductVerdict, product: dict, sources: dict[str, list[str]]) -> CheckedVerdict:
    """§3.2: a mismatch stands only with quotes that are in the sources and a suggestion in the value domain that
    differs from the current one; otherwise it is unsure (counted, no alert)."""
    if verdict.verdict != "mismatch":
        return CheckedVerdict(verdict.verdict)
    if not verdict.basis:
        return CheckedVerdict("unsure", "no_basis")
    quotes = []
    for ref in verdict.basis:
        sentences = sources.get(ref.label) or []
        if not 1 <= ref.quote_index <= len(sentences):
            return CheckedVerdict("unsure", "citation_not_in_sources")
        quotes.append((ref.label, sentences[ref.quote_index - 1]))
    treatment = verdict.suggested_treatment
    if treatment is None:
        return CheckedVerdict("unsure", "no_suggestion")
    rate = Decimal(0) if treatment == "EXEMPT" else (
        None if verdict.suggested_rate is None else Decimal(str(verdict.suggested_rate)))
    if rate is None:
        return CheckedVerdict("unsure", "no_suggestion")
    if not in_domain(treatment, rate):
        return CheckedVerdict("unsure", "rate_outside_domain")
    if treatment == product.get("treatment") and rate == Decimal(product.get("rate") or 0):
        return CheckedVerdict("unsure", "same_as_current")
    return CheckedVerdict("mismatch", None, rate, treatment, quotes)


class ProductClass(BaseModel):
    """The model's class of one product (prompt tax_alert_evaluate v3). The rate due is computed by code."""
    model_config = ConfigDict(extra="forbid")
    product_id: int
    group: Literal["not_subject", "rate_0", "rate_5", "rate_10", "unsure"] = Field(
        description="Nhóm theo mức gốc của Luật Thuế GTGT trong NGUỒN.")
    excluded_from_reduction: bool | None = Field(
        description="Chỉ khi group = rate_10 và NGUỒN có quy định giảm thuế: true nếu thuộc nhóm không được giảm, "
                    "false nếu không thuộc, null nếu không xác định được.")
    basis: list[BasisRef] = Field(description="Các câu nguồn quyết định nhóm.")
    reasoning: str = Field(description="Tối đa 2 câu: sản phẩm thuộc nhóm nào trong câu nguồn.")


class ProductClasses(BaseModel):
    model_config = ConfigDict(extra="forbid")
    classes: list[ProductClass]


GROUP_RATES = {"not_subject": ("EXEMPT", Decimal(0)), "rate_0": ("ZERO_RATED", Decimal(0)),
               "rate_5": ("TAXABLE", Decimal(5)), "rate_10": ("TAXABLE", Decimal(10))}
# NĐ 174/2025 Điều 1: goods at 10% that are not excluded pay 8% while the reduction is in force. The pinned passage
# of the reduction is only in the sources inside that period (validity filter), so the caller says whether it is.
REDUCED_RATE = Decimal(8)


def same_rate(product: dict, treatment: str, rate: Decimal) -> bool:
    if treatment in UNTAXED:
        return product.get("treatment") in UNTAXED
    return product.get("treatment") == treatment and Decimal(product.get("rate") or 0) == rate


def on_a_list(product: dict) -> bool:
    """The declared rate is one only a list of the law gives: not subject, 0% or 5%."""
    treatment = product.get("treatment")
    return treatment in UNTAXED or treatment == "ZERO_RATED" or (
        treatment == "TAXABLE" and Decimal(product.get("rate") or 0) == Decimal(5))


def check_class(cls: ProductClass, product: dict, sources: dict[str, list[str]], reduction_active: bool,
                declared_checked: bool = False) -> CheckedVerdict:
    """The model only classifies (TAX_ALERT_SCAN 19/12: asked for the rate, it applied the reduction and its exclusions
    backwards); code turns the class into the rate due on the scan date and compares it with the declared one. A
    different rate then goes through the same checks as a model mismatch (check_verdict)."""
    if cls.group == "unsure":
        return CheckedVerdict("unsure")
    treatment, rate = GROUP_RATES[cls.group]
    if cls.group == "rate_10" and reduction_active:
        if cls.excluded_from_reduction is None:
            return CheckedVerdict("unsure", "reduction_unknown")
        if not cls.excluded_from_reduction:
            rate = REDUCED_RATE
    if same_rate(product, treatment, rate):
        return CheckedVerdict("ok")
    if cls.group == "rate_10" and on_a_list(product) and not declared_checked:
        # rate_10 is "in no list": the model's absence alone is no ground to take a product off the list rate the
        # business chose (21/12: medical masks at 5% raised to 8%). The caller has the declared list read again
        # (declared_list); only when that reading finds no sentence naming the product does the mismatch stand.
        return CheckedVerdict("unsure", "absence_only")
    verdict = ProductVerdict(product_id=cls.product_id, verdict="mismatch", suggested_rate=float(rate),
                             suggested_treatment=treatment, basis=cls.basis, reasoning=cls.reasoning)
    return check_verdict(verdict, product, sources)


def due_rate(treatment: str | None, rate: Decimal | None) -> Decimal | None:
    """The VAT a declared category puts on the invoice: nothing when the goods are not taxed."""
    if treatment in UNTAXED:
        return Decimal(0)
    return None if rate is None else Decimal(rate)


LIST_CLAIMS = {"not_subject": "không thuộc diện chịu thuế GTGT", "rate_0": "nhóm thuế suất 0%",
               "rate_5": "nhóm thuế suất 5%"}
EXCLUSION_CLAIM = "nhóm hàng không được giảm thuế GTGT"
# The pinned passages (vat_rules.PINNED_RULES kind) that hold each list a business can declare.
DECLARED_LIST_KINDS = {"not_subject": "exempt", "rate_0": "rates", "rate_5": "rates"}


def declared_list(product: dict) -> str | None:
    """The list of the law the declared rate rests on (on_a_list): not_subject, rate_0 or rate_5; None otherwise."""
    treatment = product.get("treatment")
    if treatment in UNTAXED:
        return "not_subject"
    if treatment == "ZERO_RATED":
        return "rate_0"
    if treatment == "TAXABLE" and Decimal(product.get("rate") or 0) == Decimal(5):
        return "rate_5"
    return None


def list_claim(cls: ProductClass) -> str | None:
    """What a class says the product is listed in, when it rests on a sentence that names goods (prompt
    tax_alert_verify checks that sentence); None when it rests on being in no list."""
    if cls.group in LIST_CLAIMS:
        return LIST_CLAIMS[cls.group]
    return EXCLUSION_CLAIM if cls.group == "rate_10" and cls.excluded_from_reduction else None


class ProductCheck(BaseModel):
    """The second reading of one alert's basis (prompt tax_alert_verify)."""
    model_config = ConfigDict(extra="forbid")
    product_id: int
    names_product: Literal["yes", "no", "unclear"] = Field(
        description="yes: câu nguồn nêu đúng loại hàng của sản phẩm; no: không nêu; unclear: thiếu thông tin.")
    reason: str = Field(description="Một câu: tên nhóm trong câu nguồn và vì sao sản phẩm khớp hay không.")


class ProductChecks(BaseModel):
    model_config = ConfigDict(extra="forbid")
    checks: list[ProductCheck]


def alert_severity(current_treatment: str | None, current_rate: Decimal | None, suggested_treatment: str | None,
                   suggested_rate: Decimal | None, sold_recently: bool) -> str:
    """Deterministic, by what the error costs (21/12: the gap rule left almost every alert medium). Declaring less
    than is due means tax arrears and a fine: high on a product sold in the last 30 days, else medium. Declaring more
    only overcharges the buyer: low. Same rate, other treatment (0% or not subject): medium."""
    current, suggested = due_rate(current_treatment, current_rate), due_rate(suggested_treatment, suggested_rate)
    if current is None or suggested is None or suggested_treatment is None:
        return "medium"
    if suggested > current:
        return "high" if sold_recently else "medium"
    return "low" if suggested < current else "medium"


def fingerprint(product: dict, suggested_rate: Decimal | None, suggested_treatment: str | None,
                basis_document: str | None) -> str:
    """Same product content and same suggestion ⇒ same open alert (the unique index de-duplicates)."""
    key = [product.get("id"), product.get("name") or "", product.get("description") or "", product.get("category_id"),
           product.get("tax_category_id"), None if suggested_rate is None else str(Decimal(suggested_rate).normalize()),
           suggested_treatment, basis_document]
    return hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()


def scan_summary(scanned: int, alerts: list[dict], unsure: int) -> str:
    """Plain counts, no model (§3.4)."""
    if not alerts:
        head = f"Đã quét {scanned} sản phẩm: không có cảnh báo"
    else:
        by_severity = Counter(a["severity"] for a in alerts)
        levels = ", ".join(f"{by_severity[s]} {SEVERITY_NAMES[s]}" for s in ("high", "medium", "low") if by_severity[s])
        groups = ", ".join(f"{name} ({n})" for name, n in Counter(a.get("category") or "Chưa có nhóm"
                                                                  for a in alerts).most_common())
        head = f"Đã quét {scanned} sản phẩm: {len(alerts)} cảnh báo ({levels}); theo nhóm hàng: {groups}"
    tail = f". {unsure} sản phẩm chưa đủ căn cứ để kết luận, cần kế toán xem." if unsure else "."
    return head + tail
