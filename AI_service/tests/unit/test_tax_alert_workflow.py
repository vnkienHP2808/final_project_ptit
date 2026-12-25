"""Luồng 2 scan and feedback with fakes (spec 2026-11-19-tax-alert-scan §3.4, §3.5): no DB, no model."""

from datetime import datetime
from decimal import Decimal

import pytest

from app.config import Settings
from app.modules.tax_alert.application.ports import AlertNotOpen, ScanDeps
from app.modules.tax_alert.domain.rules import (
    BasisRef,
    FeedbackState,
    ProductCheck,
    ProductChecks,
    ProductClass,
    ProductClasses,
)
from app.modules.tax_alert.workflow import FeedbackRefused, answer_alert, check_product, run_scan, scope_products
from app.shared.errors import LLMUnavailableError

T0 = datetime(2026, 11, 1, 8, 0)


def product(i, rate=10, treatment="TAXABLE", category_id=1, tax_type="VAT", name=None):
    return {"id": i, "name": name or f"SP {i}", "description": "", "category_id": category_id, "category": "Đồ uống",
            "tax_category_id": 7, "updated_at": T0, "rate": None if rate is None else Decimal(rate),
            "treatment": treatment, "tax_type": tax_type}


class Products:
    def __init__(self, rows, sold=()):
        self.rows, self.sold, self.scopes = rows, set(sold), []

    async def products(self, scope):
        self.scopes.append(scope)
        rows = [r for r in self.rows if r["id"] > scope.get("after_id", 0)]
        if scope.get("product_ids"):
            rows = [r for r in rows if r["id"] in scope["product_ids"]]
        return rows[: scope["limit"]]

    async def tax_categories(self):
        return [{"id": 1, "code": "LEGACY_1", "rate": 0, "tax_type": "VAT", "treatment": "UNCLASSIFIED"},
                {"id": 5, "code": "DEMO_VAT5", "rate": Decimal(5), "tax_type": "VAT", "treatment": "TAXABLE"},
                {"id": 10, "code": "DEMO_VAT10", "rate": Decimal(10), "tax_type": "VAT", "treatment": "TAXABLE"}]

    async def sold_product_ids(self, days=30):
        return self.sold


class Sources:
    def __init__(self):
        self.calls = 0

    async def vat_rate_sources(self, on_date):
        self.calls += 1
        return [{"label": "C1", "document_number": "114/VBHN-VPQH", "structure_path": "Điều 9 Khoản 2",
                 "document_title": "Luật GTGT", "chunk_id": "ch1",
                 "quotes": ["Mức thuế suất 5% áp dụng đối với nước sạch phục vụ sản xuất và sinh hoạt."]}]


class Store:
    def __init__(self, feedback=None, mappings=(), alert=None):
        self.feedback, self.mappings, self.alert = feedback or {}, list(mappings), alert
        self.saved, self.resolved = None, None

    async def latest_feedback(self, ids):
        return self.feedback

    async def category_mappings(self, on_date):
        return self.mappings

    async def save_scan(self, job_id, decided_ids, findings):
        self.saved = (job_id, decided_ids, findings)
        return {"alerts_created": len(findings), "alerts_updated": 0, "alerts_stale": 0}

    async def get_alert(self, alert_id):
        return self.alert

    async def resolve(self, alert_id, action, chosen, reason, user_id, suggested_id):
        if self.alert["status"] != "open":
            raise AlertNotOpen(self.alert["status"])
        self.resolved = (action, chosen, reason, user_id, suggested_id)
        return {**self.alert, "status": {"confirm": "confirmed", "dismiss": "dismissed",
                                         "override": "overridden"}[action]}


class Gateway:
    def __init__(self, answer):
        self.answer, self.batches, self.tasks = answer, [], []

    async def structured_completion(self, task, system, user, schema, **kwargs):
        self.batches.append(user)
        self.tasks.append((task, kwargs.get("node_name")))
        result = self.answer(len(self.batches))
        if isinstance(result, Exception):
            raise result
        return result


def verdict(i, group="rate_10", excluded=None, basis=()):
    return ProductClass(product_id=i, group=group, excluded_from_reduction=excluded,
                        basis=[BasisRef(label=label, quote_index=q) for label, q in basis], reasoning="r")


def checks(*answers):
    return ProductChecks(checks=[ProductCheck(product_id=i, names_product=named, reason=f"lý do {i}")
                                 for i, named in answers])


def deps(rows, store=None, gateway=None, sold=(), **settings):
    return ScanDeps(Products(rows, sold), Sources(), store or Store(), gateway or Gateway(lambda n: None),
                    Settings(_env_file=None, **settings))


async def test_the_rule_layer_decides_without_the_model():
    rows = [product(1, tax_type="EXCISE"), product(2, rate=0, treatment="UNCLASSIFIED"), product(3, rate=7)]
    d = deps(rows)
    result = await run_scan(d, {"on_date": "2026-11-19"}, job_id="j1")
    assert result["scanned"] == 3 and result["rule_ok"] == 1 and result["model_evaluated"] == 0
    assert d.sources.calls == 0 and d.gateway.batches == []
    codes = {f["product"]["id"]: (f["rule_code"], f["severity"]) for f in d.store.saved[2]}
    assert codes == {2: ("unclassified", "medium"), 3: ("value_domain", "high")}
    assert d.store.saved[1] == [1, 2, 3]
    assert result["summary"].startswith("Đã quét 3 sản phẩm: 2 cảnh báo")


async def test_an_answer_on_the_same_product_version_is_not_raised_again():
    store = Store(feedback={2: FeedbackState("dismiss", T0)})
    d = deps([product(2, rate=0, treatment="UNCLASSIFIED")], store)
    assert (await run_scan(d, {}))["rule_ok"] == 1 and store.saved[2] == []
    changed = Store(feedback={2: FeedbackState("dismiss", datetime(2026, 10, 1))})
    await run_scan(deps([product(2, rate=0, treatment="UNCLASSIFIED")], changed), {})
    assert len(changed.saved[2]) == 1


async def test_a_checked_model_mismatch_becomes_an_alert_and_the_rest_are_counted():
    rows = [product(1, name="Nước sạch"), product(2), product(3), product(4)]

    def answer(n):
        if n == 2:
            return checks((1, "yes"))
        return ProductClasses(classes=[
            verdict(1, "rate_5", basis=[("C1", 1)]),
            verdict(2, "rate_5", basis=[("C9", 1)]),  # cites a passage that is not in the sources
            verdict(3, "unsure"),
            verdict(4)])  # 10% and no reduction in the sources: the declared 10% is right
    d = deps(rows, gateway=Gateway(answer), sold={1})
    result = await run_scan(d, {"on_date": "2026-11-19"})
    assert result["model_evaluated"] == 4 and result["model_ok"] == 1 and result["model_verified"] == 1
    assert [(u["product_id"], u["reason"]) for u in result["unsure"]] == [(2, "citation_not_in_sources"),
                                                                           (3, "model_unsure")]
    (finding,) = d.store.saved[2]
    assert finding["source"] == "llm" and finding["suggested_rate"] == Decimal(5)
    assert finding["confidence"] is None  # no measured confidence for a model alert
    assert finding["severity"] == "low"  # declared 10%, 5% is due: only the buyer is overcharged
    assert finding["legal_basis"][0]["chunk_id"] == "ch1" and "nước sạch" in finding["legal_basis"][0]["quote"]
    assert d.gateway.tasks[1] == ("verify", "tax_alert_verify")
    item = d.gateway.batches[1]
    assert "nhóm thuế suất 5%" in item and "nước sạch phục vụ sản xuất" in item and "Nước sạch" in item


async def test_an_alert_whose_quote_does_not_name_the_goods_is_unsure_not_raised():
    rows = [product(1, rate=8, name="Vở 96 trang"), product(2, rate=8), product(3, rate=8), product(4, rate=10)]

    def answer(n):
        if n == 2:
            return checks((1, "no"), (2, "unclear"), (3, "yes"))
        return ProductClasses(classes=[verdict(i, "rate_5", basis=[("C1", 1)]) for i in (1, 2, 3)]
                              + [verdict(4, excluded=False, basis=[("C1", 1)])])  # rests on no list: not re-read
    d = deps(rows, gateway=Gateway(answer))
    result = await run_scan(d, {"on_date": "2026-11-19"})
    assert len(d.gateway.batches) == 2 and result["model_verified"] == 3
    assert '"product_id": 4' not in d.gateway.batches[1]
    assert [(u["product_id"], u["reason"], u["reasoning"]) for u in result["unsure"]] == [
        (1, "basis_no", "lý do 1"), (2, "basis_unclear", "lý do 2")]
    assert sorted(f["product"]["id"] for f in d.store.saved[2]) == [3]


async def test_products_whose_check_failed_are_not_decided_and_no_unchecked_alert_is_raised():
    rows = [product(1, rate=8), product(2, rate=8)]

    def answer(n):
        if n == 2:
            return LLMUnavailableError("down")
        return ProductClasses(classes=[verdict(i, "rate_5", basis=[("C1", 1)]) for i in (1, 2)])
    d = deps(rows, gateway=Gateway(answer))
    result = await run_scan(d, {})
    assert result["errors"] == [{"code": "verify_failed", "error": "LLMUnavailableError", "product_ids": [1, 2]}]
    assert d.store.saved[1] == [] and d.store.saved[2] == []


async def test_a_check_the_model_left_out_is_an_error():
    def answer(n):
        return checks((1, "yes")) if n == 2 else ProductClasses(
            classes=[verdict(1, "rate_5", basis=[("C1", 1)]), verdict(2, "rate_5", basis=[("C1", 1)])])
    d = deps([product(1, rate=8), product(2, rate=8)], gateway=Gateway(answer))
    result = await run_scan(d, {})
    assert result["errors"] == [{"code": "verify_missing", "product_ids": [2]}] and d.store.saved[1] == [1]


async def test_the_model_only_classifies_and_code_applies_the_reduction_of_its_sources():
    rows = [product(1, rate=10), product(2, rate=10), product(3, rate=8)]

    def answer(n):
        return ProductClasses(classes=[verdict(1, excluded=False, basis=[("C1", 1)]),
                                       verdict(2, excluded=True), verdict(3, excluded=None)])
    d = deps(rows, gateway=Gateway(answer))
    reduction = {"label": "C2", "document_number": "174/2025/NĐ-CP", "structure_path": "Điều 1 > Khoản 1–2",
                 "document_title": "NĐ 174", "chunk_id": "ch2", "kind": "reduction",
                 "quotes": ["Giảm thuế giá trị gia tăng đối với các nhóm hàng hóa đang áp dụng mức thuế suất 10%."]}
    base = await Sources().vat_rate_sources(None)

    async def with_reduction(on_date):
        return base + [reduction]
    d.sources.vat_rate_sources = with_reduction
    result = await run_scan(d, {"on_date": "2026-11-19"})
    assert "rate" not in d.gateway.batches[0] and '"label"' in d.gateway.batches[0]  # no declared rate to anchor on
    (finding,) = d.store.saved[2]
    assert finding["product"]["id"] == 1 and finding["suggested_rate"] == Decimal(8)
    assert result["model_ok"] == 1 and [(u["product_id"], u["reason"]) for u in result["unsure"]] == [
        (3, "reduction_unknown")]


async def test_products_of_a_failed_batch_are_not_decided_so_their_alerts_stay_open():
    rows = [product(i) for i in range(1, 4)]

    def answer(n):
        return LLMUnavailableError("down") if n == 1 else ProductClasses(classes=[verdict(3)])
    d = deps(rows, gateway=Gateway(answer), tax_alert_batch_size=2)
    result = await run_scan(d, {})
    assert len(d.gateway.batches) == 2
    assert result["errors"] == [{"code": "batch_failed", "error": "LLMUnavailableError", "product_ids": [1, 2]}]
    assert d.store.saved[1] == [3]


async def test_a_verdict_the_model_left_out_is_an_error_not_an_ok():
    d = deps([product(1), product(2)], gateway=Gateway(lambda n: ProductClasses(classes=[verdict(1)])))
    result = await run_scan(d, {})
    assert result["errors"] == [{"code": "verdict_missing", "product_ids": [2]}] and d.store.saved[1] == [1]


async def test_the_scope_is_read_page_by_page_up_to_the_cap():
    d = deps([product(i) for i in range(1, 251)], tax_alert_max_products=230)
    rows = await scope_products(d, {})
    assert len(rows) == 230 and [s["after_id"] for s in d.products.scopes] == [0, 100, 200]
    assert d.products.scopes[-1]["limit"] == 30


def alert(**kw):
    return {"id": "a1", "product_id": 9, "status": "open", "suggested_rate": 5.0, "suggested_treatment": "TAXABLE",
            **kw}


async def test_confirm_returns_the_matching_erp_category_for_java_to_apply():
    store = Store(alert=alert())
    out = await answer_alert(deps([], store), "a1", "confirm", None, None, 3)
    assert out == {"alert_id": "a1", "status": "confirmed", "apply": {"product_id": 9, "tax_category_id": 5}}
    assert store.resolved == ("confirm", None, None, 3, 5)


async def test_confirm_without_a_matching_category_or_suggestion_is_refused():
    with pytest.raises(FeedbackRefused) as exc:
        await answer_alert(deps([], Store(alert=alert(suggested_rate=8.0))), "a1", "confirm", None, None, 3)
    assert exc.value.code == "no_matching_tax_category"
    with pytest.raises(FeedbackRefused) as exc:
        await answer_alert(deps([], Store(alert=alert(suggested_rate=None, suggested_treatment=None))), "a1",
                           "confirm", None, None, 3)
    assert exc.value.code == "no_suggestion"


async def test_override_applies_the_chosen_category_and_dismiss_applies_nothing():
    out = await answer_alert(deps([], Store(alert=alert())), "a1", "override", 10, "nhóm khác", 3)
    assert out["apply"] == {"product_id": 9, "tax_category_id": 10} and out["status"] == "overridden"
    out = await answer_alert(deps([], Store(alert=alert())), "a1", "dismiss", None, "đúng rồi", 3)
    assert out["apply"] is None and out["status"] == "dismissed"
    with pytest.raises(AlertNotOpen):
        await answer_alert(deps([], Store(alert=alert(status="confirmed"))), "a1", "dismiss", None, "x", 3)


class MappedStore(Store):
    async def category_mappings(self, on_date):
        return [{"category_id": 3, "allowed_rates": [5], "legal_document_id": "doc-5"}]


def form(**kw):
    return {"id": None, "name": "Nước sạch", "category_id": 3, "tax_category_id": 10, **kw}


async def test_the_form_check_reads_the_rate_from_the_erp_category_it_chose():
    # Products.tax_categories: 1 is UNCLASSIFIED, 5 is VAT 5%, 10 is VAT 10%
    out = await check_product(deps([], MappedStore()), form())
    assert out["verdict"] == "mismatch" and out["rule_code"] == "category_mapping"
    assert (out["suggested_rate"], out["suggested_treatment"], out["suggested_tax_category_id"]) == (5.0, "TAXABLE", 5)
    assert out["severity"] == "low" and out["legal_basis"] == [{"legal_document_id": "doc-5"}]  # 10% declared, 5% due
    assert (await check_product(deps([], MappedStore()), form(tax_category_id=5)))["verdict"] == "ok"


async def test_the_form_check_flags_an_unclassified_category_without_the_model():
    d = deps([])
    out = await check_product(d, form(tax_category_id=1))
    assert (out["verdict"], out["rule_code"], out["severity"]) == ("mismatch", "unclassified", "medium")
    assert d.gateway.batches == [] and d.sources.calls == 0


async def test_what_the_rules_cannot_decide_waits_for_the_scan():
    d = deps([])
    out = await check_product(d, form())
    assert out["verdict"] == "pending" and out["rule_code"] is None and d.gateway.batches == []


async def test_a_form_without_or_with_an_unknown_tax_category_stays_pending():
    assert (await check_product(deps([]), form(tax_category_id=None)))["rule_code"] == "no_tax_category"
    assert (await check_product(deps([]), form(tax_category_id=99)))["rule_code"] == "unknown_tax_category"


async def test_declaring_less_than_is_due_on_a_product_sold_recently_is_high():
    class MappingStore(Store):
        def __init__(self, rate):
            super().__init__()
            self.rate = rate

        async def category_mappings(self, on_date):
            return [{"category_id": 3, "allowed_rates": [self.rate], "legal_document_id": None}]

    under = await check_product(deps([], MappingStore(10), sold={9}), form(id=9, tax_category_id=5))
    assert under["severity"] == "high" and under["suggested_rate"] == 10.0 and under["legal_basis"] == []
    assert (await check_product(deps([], MappingStore(10)), form(id=9, tax_category_id=5)))["severity"] == "medium"
    over = await check_product(deps([], MappingStore(0), sold={9}), form(id=9))
    assert over["severity"] == "low" and over["suggested_treatment"] == "ZERO_RATED"


class ListedSources:
    """The rates of Điều 9 and the goods not subject of Điều 5, tagged by kind as vat_rules.PINNED_RULES tags them."""

    def __init__(self, kinds=("rates", "exempt")):
        self.kinds, self.calls = kinds, 0

    async def vat_rate_sources(self, on_date):
        self.calls += 1
        entries = {
            "rates": {"label": "C1", "document_number": "114/VBHN-VPQH", "structure_path": "Điều 9",
                      "document_title": "Luật GTGT", "chunk_id": "ch1", "kind": "rates",
                      "quotes": ["Mức thuế suất 5% áp dụng đối với thiết bị y tế, thước, com-pa.",
                                 "Mức thuế suất 10% áp dụng đối với hàng hóa, dịch vụ không quy định tại khoản 1 và "
                                 "khoản 2 Điều này."]},
            "exempt": {"label": "C2", "document_number": "114/VBHN-VPQH", "structure_path": "Điều 5",
                       "document_title": "Luật GTGT", "chunk_id": "ch2", "kind": "exempt",
                       "quotes": ["Muối được sản xuất từ nước biển, muối mỏ tự nhiên, muối tinh, muối i-ốt."]}}
        return [entries[k] for k in self.kinds]


async def test_a_listed_product_put_at_the_standard_rate_stands_only_when_its_declared_list_does_not_name_it():
    # 23/12: "Mì ly Modern" declared not subject to VAT was kept unsure (absence_only) in every scan, never raised.
    rows = [product(1, rate=0, treatment="EXEMPT", name="Mì ly Modern"), product(2, rate=5, name="Khẩu trang y tế"),
            product(3, rate=5, name="Bông y tế")]

    def answer(n):
        if n == 2:
            return checks((1, "no"), (2, "yes"), (3, "unclear"))
        return ProductClasses(classes=[verdict(i, basis=[("C1", 2)]) for i in (1, 2, 3)])
    d = ScanDeps(Products(rows), ListedSources(), Store(), Gateway(answer), Settings(_env_file=None))
    result = await run_scan(d, {"on_date": "2026-11-19"})
    assert d.gateway.tasks[1] == ("verify", "tax_alert_verify") and result["model_verified"] == 3
    read = d.gateway.batches[1]
    assert "Doanh nghiệp đang khai: không thuộc diện chịu thuế GTGT" in read and "muối i-ốt" in read
    assert "Doanh nghiệp đang khai: nhóm thuế suất 5%" in read and "thước, com-pa" in read
    (finding,) = d.store.saved[2]
    assert finding["product"]["id"] == 1 and finding["suggested_rate"] == Decimal(10)
    assert finding["legal_basis"][0]["chunk_id"] == "ch1"  # the model's basis, not the list that did not name it
    assert result["model_ok"] == 1  # the 5% list names medical masks: the declared rate is right
    assert [(u["product_id"], u["reason"]) for u in result["unsure"]] == [(3, "declared_unclear")]


async def test_without_the_declared_list_in_the_sources_absence_stays_unsure():
    def answer(n):
        return ProductClasses(classes=[verdict(1, basis=[("C1", 2)])])
    d = ScanDeps(Products([product(1, rate=0, treatment="EXEMPT")]), ListedSources(("rates",)), Store(),
                 Gateway(answer), Settings(_env_file=None))
    result = await run_scan(d, {"on_date": "2026-11-19"})
    assert len(d.gateway.batches) == 1 and d.store.saved[2] == []
    assert [(u["product_id"], u["reason"]) for u in result["unsure"]] == [(1, "absence_only")]
