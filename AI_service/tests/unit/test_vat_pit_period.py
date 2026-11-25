"""Period VAT and PIT from ERP figures (spec 2026-11-16 §5)."""

from decimal import Decimal

from app.modules.calculators.domain.period_common import deadline
from app.modules.calculators.domain.pit import compute_pit
from app.modules.calculators.domain.vat import compute_vat

Q3 = ["2026-07", "2026-08", "2026-09"]


def month(sales="0", returns="0", bought="0", **extra):
    return {"sales_vat": sales, "return_vat": returns, "purchase_vat": bought, "sale_count": 1, "return_count": 0,
            "purchase_count": 1 if bought != "0" else 0, "no_invoice_vat": "0", "no_invoice_count": 0,
            "cash_large_vat": "0", "cash_large_count": 0, "unpaid_large_vat": "0", "unpaid_large_count": 0, **extra}


def figures(**months):
    return {"vat_method": "DEDUCTION", "months": {k.replace("_", "-"): v for k, v in months.items()}}


def test_payable_vat_is_output_less_deductible_input_with_its_steps():
    view = compute_vat(figures(**{"2026_08": month("30000000", "1000000", "9000000"),
                                  "2026_09": month("20000000", "0", "5000000")}), Q3, Decimal(10 ** 9), "quý 3/2026")
    assert view["status"] == "computed" and view["amount"] == "35.000.000 đồng" and view["carry_forward"] is None
    assert [s["key"] for s in view["steps"]] == ["output", "input", "payable"]
    assert view["steps"][0]["result"] == "49.000.000 đồng" and view["steps"][1]["result"] == "14.000.000 đồng"
    assert view["filing"]["quarterly"] and view["filing"]["deadline"] == "31/10/2026"
    assert any("tháng 7/2026" in a for a in view["assumptions"])  # July has no data: said, counted as nothing


def test_a_negative_difference_is_carried_forward_never_payable():
    view = compute_vat(figures(**{"2026_08": month("20000000", "0", "180000000")}), Q3, None, "quý 3/2026")
    assert view["amount"] == "0 đồng" and view["carry_forward"] == "160.000.000 đồng"
    assert view["steps"][-1]["key"] == "carry" and view["steps"][-1]["basis"] == "vat.carry_forward"
    assert "âm" not in view["amount"]
    assert any("50 tỷ" in a for a in view["assumptions"])  # no prior-year revenue: quarterly filing assumed


def test_purchases_without_invoice_or_paid_in_cash_are_not_deducted_unpaid_ones_are_with_an_assumption():
    data = month("50000000", "0", "30000000", no_invoice_vat="4000000", no_invoice_count=2, cash_large_vat="6000000",
                 cash_large_count=1, unpaid_large_vat="8000000", unpaid_large_count=3)
    view = compute_vat(figures(**{"2026_09": data}), ["2026-09"], Decimal(10 ** 9), "tháng 9/2026")
    assert view["steps"][1]["result"] == "20.000.000 đồng" and view["amount"] == "30.000.000 đồng"
    text = " ".join(view["assumptions"])
    assert "2 phiếu nhập không có số hóa đơn" in text and "trả bằng tiền mặt" in text and "3 phiếu nhập" in text


def test_above_fifty_billion_files_monthly_and_direct_method_is_not_computed():
    view = compute_vat(figures(**{"2026_09": month("1000", "0", "0")}), ["2026-09"], Decimal(60 * 10 ** 9),
                       "tháng 9/2026")
    assert view["filing"] == {**view["filing"], "quarterly": False, "deadline": "20/10/2026"}
    direct = compute_vat({**figures(**{"2026_09": month()}), "vat_method": "DIRECT"}, ["2026-09"], None, "tháng 9")
    assert direct["status"] == "not_applicable" and direct["amount"] is None


def test_a_period_without_any_data_is_no_data_not_zero():
    view = compute_vat(figures(), ["2026-01", "2026-02", "2026-03"], None, "quý 1/2026")
    assert view["status"] == "no_data" and view["amount"] is None and "quý 1/2026" in view["reason"]
    assert compute_pit(figures(), Q3, "quý 3/2026")["status"] == "no_data"


def payroll(pit, status="final", employees=36):
    return {"payroll": {status: {"employees": employees, "total_income": "600000000", "taxable_income": "1",
                                 "pit_amount": pit}}}


def test_pit_sums_the_approved_payrolls_and_names_drafts_and_empty_months():
    data = figures(**{"2026_08": payroll("6038926"), "2026_09": payroll("6038927"),
                      "2026_10": payroll("2000000", "draft")})
    view = compute_pit(data, ["2026-08", "2026-09", "2026-10"], "tháng 8–10/2026")
    assert view["amount"] == "12.077.853 đồng" and view["employees"] == 36
    assert view["steps"][0]["substituted"] == "6.038.926 đồng (tháng 8/2026) + 6.038.927 đồng (tháng 9/2026)"
    assert any("tháng 10/2026 còn ở trạng thái nháp" in a for a in view["assumptions"])
    q3 = compute_pit(data, Q3, "quý 3/2026")
    assert any("tháng 7/2026" in a for a in q3["assumptions"]) and q3["filing"]["deadline"] == "31/10/2026"


def test_deadlines_roll_over_the_year():
    assert deadline(["2026-12"], True) == "31/01/2027" and deadline(["2026-12"], False) == "20/01/2027"


def given(**values):
    return {k: {"value": v, "fact_id": "F1", "approximate": False, "hypothetical": False} for k, v in values.items()}


def test_the_users_input_vat_and_carried_credit_change_the_payable():
    data = figures(**{"2026_09": month("50000000", "0", "30000000")})
    view = compute_vat(data, ["2026-09"], Decimal(10 ** 9), "tháng 9/2026",
                       given(vat_input_other="5000000", vat_carried="4000000"))
    assert view["steps"][1]["result"] == "35.000.000 đồng" and view["amount"] == "11.000.000 đồng"
    assert view["missing"] == [] and view["user_figures"] == ["5.000.000 đồng", "4.000.000 đồng"]
    big = compute_vat(data, ["2026-09"], Decimal(10 ** 9), "tháng 9/2026", given(vat_carried="30000000"))
    assert big["amount"] == "0 đồng" and big["carry_forward"] == "10.000.000 đồng"
    assert big["steps"][-1]["substituted"] == "30.000.000 đồng + 30.000.000 đồng − 50.000.000 đồng"
    assert len(big["missing"]) == 1 and "dịch vụ" in big["missing"][0]


def test_pit_adds_what_was_withheld_outside_the_payroll():
    payroll = {"final": {"pit_amount": "1000000", "employees": 3, "total_income": "90000000"}}
    data = {"months": {"2026-09": {"payroll": payroll}}}
    view = compute_pit(data, ["2026-09"], "tháng 9/2026", given(pit_other="250000"))
    assert view["amount"] == "1.250.000 đồng" and view["missing"] == []
    assert view["steps"][0]["substituted"].endswith("+ 250.000 đồng (ngoài bảng lương, người dùng nêu)")
