"""VAT of a period by the deduction method from ERP figures (spec 2026-11-16 §5). Pure, no I/O.

Payable = output VAT (sales less returns) − deductible input VAT (114/VBHN-VPQH Điều 11). Input VAT counts the
completed purchases with a supplier invoice number, less those of 5 million đồng or more paid in cash
(18/VBHN-BTC Điều 23 khoản 11); unpaid ones of that size count on the stated assumption that they will be paid
by non-cash means. A negative difference is carried forward (114/VBHN-VPQH Điều 14), never shown as payable.
Quarterly filing needs a prior-year revenue of 50 tỷ or less (89/2026/TT-BTC Điều 19); without that figure the
business's current size decides the assumption (feedback 16/11).
"""

from decimal import Decimal

from app.modules.calculators.domain.period_common import (
    QUARTERLY_LIMIT,
    count,
    coverage,
    deadline,
    less,
    money,
    month_label,
    months_label,
    run_rate,
    step,
    total,
)

# What the answer asks the user for, one line each. The words outside brackets must be ones quotes.read_amount
# understands, and {span} names the period: the user may answer in these very words ("Điền vào ô chat" keeps them,
# without the brackets; tests/unit/test_clarification_readable.py).
MISSING = {
    "vat_input_other": "thuế GTGT đầu vào của hóa đơn mua dịch vụ và chi phí khác không qua phiếu nhập hàng {span} "
                       "(điện, nước, thuê mặt bằng, vận chuyển…)",
    "vat_carried": "số thuế GTGT còn được khấu trừ chuyển từ kỳ trước (nếu có)",
}


def _has_data(month: dict) -> bool:
    return bool(month.get("sale_count") or month.get("return_count") or month.get("purchase_count"))


def _filing(months: list[str], with_data: list[str], prior: Decimal | None, rate: Decimal | None) -> tuple[dict, str]:
    """The filing period, its deadlines and the assumption it rests on."""
    if prior is not None:
        quarterly = prior <= QUARTERLY_LIMIT
        note = f"Doanh thu năm trước trên hệ thống {money(prior)}: " + (
            "được chọn khai thuế GTGT theo quý." if quarterly else "khai thuế GTGT theo tháng.")
    else:
        quarterly = rate is not None and rate <= QUARTERLY_LIMIT
        note = (f"Hệ thống không có doanh thu năm trước; doanh thu bình quân các tháng có số liệu quy ra cả năm khoảng "
                f"{money(rate)}, " + ("không quá 50 tỷ đồng, nên giả định doanh nghiệp chọn khai thuế GTGT theo quý."
                                     if quarterly else "trên 50 tỷ đồng, nên giả định doanh nghiệp khai thuế GTGT "
                                                       "theo tháng (khai theo quý chỉ khi doanh thu năm trước từ 50 "
                                                       "tỷ đồng trở xuống)."))
    if quarterly:
        deadlines = [{"months": months_label(months), "deadline": deadline(months, True)}]
    else:
        deadlines = [{"months": month_label(m), "deadline": deadline([m], False)} for m in with_data]
    return {"quarterly": quarterly, "deadlines": deadlines, "deadline": deadlines[-1]["deadline"],
            "basis": "filing.deadline", "quarterly_basis": "vat.quarterly",
            "prior_revenue": None if prior is None else money(prior),
            "run_rate": None if rate is None else money(rate)}, note


def compute_vat(figures: dict, months: list[str], prior_revenue: Decimal | None, span: str,
                inputs: dict | None = None) -> dict:
    """The VAT of the months asked, as plain data (status computed | no_data | not_applicable). `inputs` are the
    user's figures read by code (income.read_period_inputs): the input VAT of services and other costs, added to the
    deductible input VAT, and the credit carried from the previous period, deducted from the payable (feedback 16/11:
    the figures the answer asked for were never used)."""
    inputs = inputs or {}
    view = {"tax": "VAT", "span": span, "months": months, "steps": [], "assumptions": [], "missing": [],
            "amount": None, "carry_forward": None, "filing": None}
    if figures.get("vat_method") != "DEDUCTION":
        method = {"DIRECT": "phương pháp trực tiếp trên doanh thu"}.get(figures.get("vat_method"), "chưa khai báo")
        return {**view, "status": "not_applicable",
                "reason": f"Phương pháp tính thuế GTGT của doanh nghiệp trên hệ thống: {method}. Phép tính tự động "
                          "chỉ áp dụng cho phương pháp khấu trừ.",
                "missing": ["phương pháp tính thuế GTGT doanh nghiệp đang áp dụng"]}
    with_data, without, note = coverage(figures, months, _has_data)
    view["months_without_data"] = without
    if not with_data:
        return {**view, "status": "no_data",
                "reason": f"Hệ thống không có hóa đơn bán ra hay phiếu nhập hàng nào của {span}."}
    sold, returned = total(figures, months, "sales_vat"), total(figures, months, "return_vat")
    output = sold - returned
    bought = total(figures, months, "purchase_vat")
    no_invoice, cash = total(figures, months, "no_invoice_vat"), total(figures, months, "cash_large_vat")
    other = Decimal(inputs["vat_input_other"]["value"]) if "vat_input_other" in inputs else Decimal(0)
    carried = Decimal(inputs["vat_carried"]["value"]) if "vat_carried" in inputs else Decimal(0)
    deductible = bought - no_invoice - cash + other
    difference = output - deductible - carried
    steps = [
        step("output", "Thuế GTGT đầu ra", less(sold, "hóa đơn bán", [(returned, "hóa đơn trả hàng")]),
             money(output), "vat.formula"),
        step("input", "Thuế GTGT đầu vào được khấu trừ",
             less(bought, "phiếu nhập đã hoàn thành", [(no_invoice, "phiếu không có số hóa đơn"),
                                                       (cash, "phiếu từ 5 triệu đồng trả bằng tiền mặt")])
             + (f" + {money(other)} (dịch vụ, chi phí khác người dùng nêu)" if other else ""),
             money(deductible), "vat.non_cash"),
        step("payable", "Thuế GTGT phải nộp", f"{money(output)} − {money(deductible)}"
             + (f" − {money(carried)} (kỳ trước chuyển sang, người dùng nêu)" if carried else ""),
             money(max(difference, Decimal(0))) + (f" (chênh lệch {money(difference)})" if difference < 0 else ""),
             "vat.formula"),
    ]
    assumptions = list(note)
    if difference < 0:
        steps.append(step("carry", "Thuế GTGT đầu vào chưa khấu trừ hết, chuyển sang kỳ sau",
                          f"{money(deductible)}" + (f" + {money(carried)}" if carried else "") + f" − {money(output)}",
                          money(-difference), "vat.carry_forward"))
    unpaid, unpaid_n = total(figures, months, "unpaid_large_vat"), count(figures, months, "unpaid_large_count")
    if unpaid_n:
        assumptions.append(f"{unpaid_n} phiếu nhập từ 5 triệu đồng trở lên chưa thanh toán đủ (thuế đầu vào "
                           f"{money(unpaid)}) được tính là được khấu trừ, với giả định sẽ thanh toán không dùng "
                           "tiền mặt.")
    if no_invoice:
        assumptions.append(f"{count(figures, months, 'no_invoice_count')} phiếu nhập không có số hóa đơn của nhà cung "
                           f"cấp (thuế {money(no_invoice)}) không được tính là được khấu trừ.")
    if cash:
        assumptions.append(f"{count(figures, months, 'cash_large_count')} phiếu nhập từ 5 triệu đồng trở lên trả "
                           f"bằng tiền mặt (thuế {money(cash)}) không được tính là được khấu trừ.")
    if "vat_carried" not in inputs:
        assumptions.append("Chưa tính số thuế GTGT còn được khấu trừ chuyển từ kỳ trước (coi như bằng 0).")
    given = [k for k in MISSING if k in inputs]
    filing, filing_note = _filing(months, with_data, prior_revenue, run_rate(figures, with_data))
    assumptions.append(filing_note)
    return {**view, "status": "computed", "steps": steps, "assumptions": assumptions,
            "missing": [text.format(span=span) for key, text in MISSING.items() if key not in inputs],
            "given": given,
            "user_figures": [money(Decimal(inputs[k]["value"])) for k in given],
            "amount": money(max(difference, Decimal(0))),
            "carry_forward": money(-difference) if difference < 0 else None, "filing": filing,
            "months_with_data": [month_label(m) for m in with_data], "data_months": with_data,
            "covered": months_label(with_data)}
