"""Taxable income from its parts (spec 2026-11-15-cit-revenue-from-invoices §10, phase 2). Pure functions, no I/O.

113/VBHN-VPQH Điều 7:
    Thu nhập chịu thuế = Doanh thu − Các khoản chi được trừ + Các khoản thu nhập khác
    Thu nhập tính thuế = Thu nhập chịu thuế − Thu nhập được miễn thuế − Các khoản lỗ được kết chuyển
The signs are code: the stored passage lost the table's brackets and reads "+ Các khoản lỗ".

When the user gave no taxable income, code computes it for the period asked (a year, a quarter or a run of months)
from the revenue of that period (the user's, else the invoices) and the deductible costs the user gave. Other
income, exempt income and losses carried forward count as 0 when the user did not mention them, and the answer
says so. Code never judges which costs are deductible: the figure is the user's.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.shared.calculation import INCOME_OPTIONAL as OPTIONAL
from app.shared.calculation import CitFact, LegalBasis
from app.shared.money import format_vnd
from app.shared.periods import months_asked, span_label

# the passage the formula rests on, pinned like the calculator's own bases (not a calculator_rules row: see plan)
DERIVATION_BASIS = LegalBasis("", "113/VBHN-VPQH", "Điều 7", "", "Thu nhập chịu thuế")
PART_NAMES = {
    "revenue": "doanh thu {span} (chưa gồm VAT)",
    "cost": "tổng chi phí được trừ {span}",
    "other_income": "thu nhập khác",
    "exempt_income": "thu nhập được miễn thuế",
    "loss_carried": "lỗ được kết chuyển",
}
# Data from the system has no passage to cite: alone in a statement it is dropped, or the model moves it to "missing"
# (live 15/11 "thuế TNDN năm nay bao nhiêu"). Written inside the statement that asks for the figures, it rides that
# statement's citation, and its numbers are known to the number check (cit_calculation.calculation_known).
WITH_QUESTION = ("Viết câu này ngay trong statement hỏi lại số liệu (statement đó dẫn [C#] như mọi statement); không "
                 "tách thành statement riêng và không đưa vào missing.")
FORMULA = ("Doanh thu − Chi phí được trừ + Thu nhập khác − Thu nhập được miễn thuế − Lỗ được kết chuyển")
# spec 2026-11-16: the figures still missing (prior-year revenue, real costs, months without data) are listed by code
# in the "cần bổ sung" block; live 16/11 the agent also filed them as missing sources, which flags an expert
DATA_GAPS = ("Các số còn thiếu (doanh thu năm trước, quan hệ liên kết, chi phí thực tế, tháng không có số liệu) đã "
             "được hệ thống liệt kê ở mục cần bổ sung: không đưa chúng vào missing, không tự đặt câu hỏi lại")


@dataclass(frozen=True)
class Span:
    year: int
    months: tuple[int, int] = (1, 12)

    @property
    def annual(self) -> bool:
        return self.months == (1, 12)

    @property
    def label(self) -> str:
        return span_label(self.months, self.year)


def asked_span(texts: list[str], tax_year: int) -> Span:
    """The quarter or run of months the question asks about, else the tax year."""
    for text in texts:
        found = months_asked(text)
        if found is not None:
            return Span(found[1] or tax_year, found[0])
    return Span(tax_year)


def tier_scenarios(tiers: list[dict], prior_year: int) -> list[dict]:
    """One assumed prior-year revenue per rate row (spec 2026-11-16 §5, "tính luôn với giả định"): the row's upper
    bound, else one đồng above its lower bound; with "not related party" assumed when the row excludes it. The
    calculator then computes each case; the answer shows them all and asks for the real revenue."""
    cases = []
    for tier in sorted(tiers, key=lambda t: Decimal(t["rate"])):
        low, high = tier.get("revenue_min_exclusive"), tier.get("revenue_max")
        if high is None and low is None:
            continue
        revenue = Decimal(high) if high is not None else Decimal(low) + 1
        bounds = (f"trên {format_vnd(Decimal(low))} đến {format_vnd(Decimal(high))}" if low and high else
                  f"từ {format_vnd(Decimal(high))} trở xuống" if high else f"trên {format_vnd(Decimal(low))}")
        unrelated = "related_party" in tier.get("not_for", [])
        cases.append({"rate": tier["rate"], "revenue": str(revenue), "unrelated": unrelated, "low": low, "high": high,
                      "condition": f"doanh thu năm {prior_year} {bounds}"
                      + (", doanh nghiệp không là công ty con và không có quan hệ liên kết" if unrelated else "")})
    return cases


def scenario_facts(case: dict, prior_year: int) -> list[CitFact]:
    """The assumed facts of one case: code-made, never in the history (source "assumed")."""
    facts: list[CitFact] = [{"fact_id": f"assumed:revenue:{case['rate']}", "field": "revenue",
                             "period": f"năm {prior_year}", "assertion": "hypothetical", "quote": "",
                             "superseded": False, "amount": case["revenue"], "bound": "exact", "source": "assumed"}]
    if case["unrelated"]:
        facts.append({"fact_id": f"assumed:related_party:{case['rate']}", "field": "related_party", "period": None,
                      "assertion": "hypothetical", "quote": "", "superseded": False, "value": False,
                      "source": "assumed"})
    return facts


def scenario_lines(view: dict | None) -> list[str]:
    """The data lines about the provisional amount per rate, when the prior-year revenue is unknown."""
    cases = (view or {}).get("rate_scenarios") or []
    if not cases:
        return []
    prior = view["tax_year"] - 1
    size = view.get("run_rate")
    likely = likely_case(cases, size)
    lines = [f"- Hệ thống không có đủ doanh thu năm {prior} nên chưa chọn được một thuế suất. " + (
        f"Doanh thu bình quân các tháng có số liệu quy ra cả năm khoảng {format_vnd(Decimal(size))}: chỉ viết trường "
        "hợp phù hợp quy mô này làm số chính, trong MỘT statement; các mức thuế suất khác đã được hệ thống ghi ở phần "
        "lưu ý, không viết lại. " if size and likely else "Nêu đủ các trường hợp. ")
             + "Dẫn [C#] của mức thuế suất; nói rõ cần doanh thu năm trước để biết chắc. "
             + DATA_GAPS + ":"]
    for case in [likely] if likely else cases:
        cite = f" [{case['source']}]" if case.get("source") else ""
        tag = " (phù hợp quy mô hiện tại)" if likely else ""
        lines.append(f"  + Nếu {case['condition']}{tag}: thuế suất {case['rate_text']}, {case['substituted']} = "
                     f"{case['amount']}{cite}")
    return lines


def unlikely_cases(view: dict | None) -> list[str]:
    """The rate cases the business's size makes unlikely, one short note each, written by code beside the answer
    (feedback 16/11: a paragraph per case made the answer long)."""
    cases = (view or {}).get("rate_scenarios") or []
    likely = likely_case(cases, (view or {}).get("run_rate"))
    if likely is None:
        return []
    return [f"Thuế TNDN: nếu {case['condition']} thì thuế suất {case['rate_text']}, số tạm tính {case['amount']} "
            "(khó xảy ra với quy mô hiện tại)." for case in cases if case is not likely]


def likely_case(cases: list[dict], size) -> dict | None:
    """The rate case whose revenue bounds hold the business's current yearly size, if any."""
    if not size:
        return None
    size = Decimal(size)
    for case in cases:
        low, high = case.get("low"), case.get("high")
        if (low is None or size > Decimal(low)) and (high is None or size <= Decimal(high)):
            return case
    return None


def run_rate(view: dict | None) -> str | None:
    """The span's revenue from the invoices scaled to a year by the months that have data (feedback 16/11)."""
    income = view or {}
    revenue, costs = income.get("revenue") or {}, income.get("cost_erp") or {}
    if revenue.get("source") != "erp_invoices" or not costs:
        return None
    months = income["months"][1] - income["months"][0] + 1 - len(costs.get("months_without_data", []))
    return str((Decimal(revenue["amount"]) / months * 12).quantize(Decimal(1))) if months > 0 else None


def with_insurance(costs: dict | None, inputs: dict) -> dict | None:
    """The ERP costs plus the employer's social insurance the user gave (PERIOD_INPUTS employer_insurance)."""
    if costs is None or "employer_insurance" not in inputs:
        return costs
    insurance = Decimal(inputs["employer_insurance"]["value"])
    return {**costs, "amount": str(Decimal(costs["amount"]) + insurance), "employer_insurance": str(insurance)}


def erp_costs(figures: dict | None, span: Span) -> dict | None:
    """Deductible costs of the span on the ERP (spec 2026-11-16 §5): cost of goods sold at each variant's current cost
    price plus the income of the approved or paid payrolls. None without any month of data. Other costs (rent,
    utilities, depreciation…) are not on the ERP: the answer says so and asks for them."""
    if not figures:
        return None
    keys = [f"{span.year}-{m:02d}" for m in range(span.months[0], span.months[1] + 1)]
    rows = [figures["months"][k] for k in keys if k in figures.get("months", {})]
    if not rows:
        return None
    cogs = sum((Decimal(r.get("cogs", 0)) for r in rows), Decimal(0)).quantize(Decimal(1))
    payroll = sum((Decimal(((r.get("payroll") or {}).get("final") or {}).get("total_income", 0)) for r in rows),
                  Decimal(0)).quantize(Decimal(1))
    without = [f"tháng {int(k[5:])}/{k[:4]}" for k in keys if k not in figures["months"]]
    insured = sum((Decimal(((r.get("payroll") or {}).get("final") or {}).get("insurance_base", 0)) for r in rows),
                  Decimal(0)).quantize(Decimal(1))
    return {"amount": str(cogs + payroll), "cogs": str(cogs), "payroll": str(payroll), "months_without_data": without,
            "insurance_base": str(insured), "cogs_basis": figures.get("cogs_basis", "current_cost")}


def derivation(parts: dict, unclear: list[str], span: Span, invoices: dict | None,
               costs: dict | None = None) -> dict:
    """The taxable income of the span as plain data: its inputs, or what is missing. `parts` are the user's figures
    of the span as the calculator read them (CitCalculatorPort.income_parts); `invoices` is what the invoices of the
    span say (cit_calculation.erp_revenue plus `used`), used for the revenue the user did not give."""
    view: dict = {"span": span.label, "year": span.year, "months": list(span.months), "annual": span.annual}
    if "revenue" in parts:
        view["revenue"] = {"amount": parts["revenue"]["value"], "source": "user"}
    elif invoices and invoices.get("used"):
        view["revenue"] = {"amount": invoices["amount"], "source": "erp_invoices"}
    if invoices:
        view["invoices"] = invoices
    values = {f: Decimal(p["value"]) for f, p in parts.items() if f != "revenue"}
    if "cost" not in values and costs is not None:  # the ERP's, never over the user's own figure
        values["cost"] = Decimal(costs["amount"])
        view["cost_erp"] = costs
    for field in ("cost", *OPTIONAL):
        if field in values:
            view[field] = str(values[field])
    missing = [f for f in ("revenue", "cost") if f not in view or f in unclear]
    missing += [f for f in OPTIONAL if f in unclear]
    view["missing"] = missing
    view["assumed_zero"] = [f for f in OPTIONAL if f not in values and f not in unclear]
    view["approximate"] = any(p["approximate"] for p in parts.values()) or "cost_erp" in view
    view["hypothetical"] = any(p["hypothetical"] for p in parts.values())
    if not missing:
        income = (Decimal(view["revenue"]["amount"]) - values["cost"] + values.get("other_income", Decimal(0))
                  - values.get("exempt_income", Decimal(0)) - values.get("loss_carried", Decimal(0)))
        view["income"] = str(income)
    return view


def income_fact(view: dict, tax_year: int) -> CitFact:
    """The calculator's taxable income: computed by code, so it carries the amount and no user quote."""
    return {"fact_id": f"derived:taxable_income:{view['span']}", "field": "taxable_income",
            "period": f"năm {tax_year}", "assertion": "hypothetical" if view["hypothetical"] else "reported",
            "quote": "", "superseded": False, "amount": view["income"], "bound": "exact",
            "approximate": view["approximate"], "source": "derived"}


def _vnd(value: str) -> str:
    amount = Decimal(value)
    return ("âm " + format_vnd(-amount)) if amount < 0 else format_vnd(amount)


def derivation_step(view: dict, source: str | None) -> dict | None:
    """The step shown before the calculator's own: how the taxable income of the span was made."""
    if "income" not in view:
        return None
    # a part that is 0 is left out (feedback 16/11: "+ 0 đồng thu nhập khác − 0 đồng…" read as noise)
    signs = {"other_income": "+", "exempt_income": "−", "loss_carried": "−"}
    terms = [f"{format_vnd(abs(Decimal(view['revenue']['amount'])))} − {format_vnd(abs(Decimal(view['cost'])))}"]
    terms += [f"{signs[f]} {format_vnd(abs(Decimal(view[f])))}" for f in OPTIONAL if Decimal(view.get(f, "0"))]
    return {"label": f"Xác định thu nhập tính thuế {view['span']}", "substituted": " ".join(terms),
            "result": _vnd(view["income"]), "source": source, "quote": None}


def derivation_lines(view: dict | None) -> list[str]:
    """The data lines for the agent about the taxable income of the span."""
    if not view:
        return []
    span = view["span"]
    lines = []
    if "income" in view and view.get("cost_erp"):
        return erp_derivation_lines(view)
    if "income" in view:
        invoices = view.get("invoices") or {}
        count = f"{invoices.get('sale_count', 0):,}".replace(",", ".")
        revenue = (f"{format_vnd(Decimal(view['revenue']['amount']))} theo hóa đơn trên hệ thống ({count} hóa đơn "
                   f"bán, từ {invoices.get('first')} đến "
                   f"{invoices.get('last')}, đã trừ trả hàng và chiết khấu, chưa gồm VAT; nói rõ nguồn này và mời "
                   "người dùng sửa nếu khác)" if view["revenue"]["source"] == "erp_invoices"
                   else f"{format_vnd(Decimal(view['revenue']['amount']))} người dùng nêu")
        given = [f"{PART_NAMES[f]} {format_vnd(Decimal(view[f]))}" for f in OPTIONAL if f in view]
        erp = view.get("cost_erp")
        basis = ("theo giá vốn bình quân lúc xuất bán" if erp and erp.get("cogs_basis") == "sale_snapshot" else
                 "TẠM theo giá vốn hiện tại của từng mã hàng vì hệ thống chưa lưu giá vốn lúc xuất kho, nên chưa "
                 "chính xác (giá vốn đúng là giá bình quân gia quyền hoặc FIFO lúc xuất kho; câu trả lời phải nói rõ)")
        insurance = (f", cộng BHXH, BHYT, BHTN doanh nghiệp đóng {format_vnd(Decimal(erp['employer_insurance']))} "
                     "người dùng nêu)" if erp and erp.get("employer_insurance") else
                     "; CHƯA GỒM BHXH, BHYT, BHTN doanh nghiệp đóng)")
        cost = (f"chi phí được trừ lấy từ hệ thống {format_vnd(Decimal(view['cost']))} (giá vốn hàng bán "
                f"{format_vnd(Decimal(erp['cogs']))} {basis}, cộng tổng thu nhập trong bảng lương đã duyệt "
                f"{format_vnd(Decimal(erp['payroll']))}{insurance}" if erp else
                f"chi phí được trừ do người dùng cung cấp {format_vnd(Decimal(view['cost']))}")
        lines.append(f"- Thu nhập tính thuế {span} tính bằng {FORMULA}: doanh thu {revenue}, {cost}"
                     + (f", {', '.join(given)}" if given else "")
                     + ". Câu trả lời nêu từng số này và kết quả bước xác định thu nhập tính thuế"
                     + ("; nói rõ chi phí lấy từ hệ thống CHƯA GỒM các chi phí không có trên hệ thống (thuê mặt bằng, "
                        "điện nước, khấu hao, chi phí khác) nên số thuế tạm tính có thể cao hơn thực tế, và mời "
                        "người dùng cho tổng chi phí được trừ thực tế để tính lại" if erp else
                        ", nói rõ phép tính dùng chi phí được trừ người dùng cung cấp")
                     + "; khoản chi nào được trừ do kế toán xác định.")
        partial = invoices.get("partial") and view["revenue"]["source"] == "erp_invoices"
        without = (erp or {}).get("months_without_data") or []
        if partial or without:
            lines.append(f"- Hóa đơn trên hệ thống của {span} chỉ có từ {invoices.get('first')} đến "
                         f"{invoices.get('last')}" + (f"; không có số liệu của {', '.join(without)}" if without else "")
                         + ". Phép tính coi như không phát sinh trong phần còn thiếu; câu trả lời nói rõ giả định này.")
        if erp:
            lines.append(f"- {DATA_GAPS}.")
        if view["assumed_zero"]:
            names = ", ".join(PART_NAMES[f] for f in view["assumed_zero"])
            lines.append(f"- Phép tính coi {names} bằng 0 vì người dùng chưa nêu; câu trả lời phải nói giả định này "
                         "và mời người dùng cho số nếu có.")
        if not view["annual"]:
            lines.append(f"- Số thuế ở trên là số TẠM TÍNH theo thu nhập của {span}, để tham khảo, không phải số "
                         "phải nộp chính thức; nói rõ như vậy.")
        return lines
    names = [PART_NAMES[f].format(span=span) for f in view["missing"]]
    cite = f" [{view['source']}]" if view.get("source") else ""
    lines.append(f"- Chưa có thu nhập tính thuế {span}. Có thể tính từ {FORMULA}{cite}: câu trả lời hỏi một lần đủ các "
                 f"số còn thiếu: {'; '.join(names)}; và thu nhập khác, thu nhập được miễn thuế, lỗ được kết chuyển "
                 f"nếu có (không có thì nói \"không có\"); hoặc thu nhập tính thuế {span} nếu đã có sẵn."
                 + (f" Cùng lần hỏi đó, hỏi thêm để chọn thuế suất: {'; '.join(view['also_asked'])}."
                    if view.get("also_asked") else ""))
    invoices = view.get("invoices") or {}
    if "revenue" in view and view["revenue"]["source"] == "erp_invoices":
        lines.append(f"- Doanh thu {span} theo hóa đơn trên hệ thống: {format_vnd(Decimal(view['revenue']['amount']))}"
                     " (chưa gồm VAT); nêu số này trong câu hỏi lại để người dùng xem. " + WITH_QUESTION)
    elif invoices.get("amount") is not None:
        lines.append(f"- Hóa đơn trên hệ thống của {span} chỉ có từ {invoices['first']} đến {invoices['last']} (tổng "
                     f"{format_vnd(Decimal(invoices['amount']))}, chưa gồm VAT), chưa đủ cả kỳ nên không dùng; nêu "
                     f"số này để người dùng tham khảo khi hỏi doanh thu {span}. " + WITH_QUESTION)
    elif invoices.get("denied"):
        lines.append("- Tài khoản người hỏi không có quyền xem doanh thu trên hệ thống: hỏi người dùng tự cho doanh "
                     f"thu {span}. " + WITH_QUESTION)
    return lines


def erp_derivation_lines(view: dict) -> list[str]:
    """The taxable income made from the ERP's figures, for the agent: one line, and one statement asked for. Where
    the figures come from and what they assume are notes code shows beside the answer (erp_derivation_notes);
    live 16/11 the agent, told to state each of them, wrote a 1.200-character CIT paragraph."""
    erp = view["cost_erp"]
    parts = [f"giá vốn hàng bán {format_vnd(Decimal(erp['cogs']))}", f"lương {format_vnd(Decimal(erp['payroll']))}"]
    if erp.get("employer_insurance"):
        parts.append(f"BHXH, BHYT, BHTN doanh nghiệp đóng {format_vnd(Decimal(erp['employer_insurance']))} người dùng "
                     "nêu")
    given = [f"{PART_NAMES[f]} {format_vnd(Decimal(view[f]))}" for f in OPTIONAL if Decimal(view.get(f, "0"))]
    cite = f" [{view['source']}]" if view.get("source") else ""
    revenue = format_vnd(Decimal(view["revenue"]["amount"]))
    return [f"- Thu nhập tính thuế {view['span']} = doanh thu {revenue} − chi phí "
            f"được trừ {format_vnd(Decimal(view['cost']))} ({' + '.join(parts)})"
            + (f", {', '.join(given)}" if given else "") + f" = {_vnd(view['income'])}{cite}. Viết thuế TNDN trong MỘT "
            "statement, tối đa hai câu: số thuế tạm tính, thu nhập tính thuế và cách xác định. Nguồn doanh thu, các "
            "giả định (tháng không có số liệu, khoản coi bằng 0, chi phí chưa gồm) và việc đây là số tạm tính tham "
            f"khảo đã được hệ thống ghi ở phần lưu ý: không viết lại. {DATA_GAPS}."]


def erp_derivation_notes(view: dict | None, months_shown: bool = False) -> list[str]:
    """The notes beside the answer for a taxable income made from the ERP's figures (erp_derivation_lines);
    `months_shown`: the answer's summary already names the months without data."""
    if not view or "income" not in view or not view.get("cost_erp"):
        return []
    notes = []
    invoices = view.get("invoices") or {}
    if view["revenue"]["source"] == "erp_invoices":
        count = f"{invoices.get('sale_count', 0):,}".replace(",", ".")
        notes.append(f"Thuế TNDN: doanh thu {format_vnd(Decimal(view['revenue']['amount']))} lấy theo {count} hóa đơn "
                     f"bán trên hệ thống từ {invoices.get('first')} đến {invoices.get('last')}, đã trừ trả hàng và "
                     "chiết khấu, chưa gồm VAT.")
    without = view["cost_erp"].get("months_without_data") or []
    if without and not months_shown:
        notes.append(f"Thuế TNDN: hệ thống không có số liệu {', '.join(without)}; phép tính coi như không phát sinh.")
    if view["assumed_zero"]:
        names = ", ".join(PART_NAMES[f] for f in view["assumed_zero"])
        notes.append(f"Thuế TNDN: {names} coi bằng 0 vì chưa có số.")
    if not view["annual"]:
        notes.append(f"Thuế TNDN: số thuế là số tạm tính theo thu nhập {view['span']} để tham khảo, không phải số phải "
                     "nộp chính thức; khoản chi nào được trừ do kế toán xác định.")
    return notes


def derivation_known(view: dict | None) -> list[str]:
    """Every figure of the derivation, accepted by the number check like the calculator's own."""
    if not view:
        return []
    erp = view.get("cost_erp") or {}
    values = [view.get("revenue", {}).get("amount"), *(view.get(f) for f in ("cost", *OPTIONAL, "income")),
              erp.get("cogs"), erp.get("payroll"), erp.get("insurance_base"), erp.get("employer_insurance")]
    invoices = view.get("invoices") or {}
    extra = []
    if invoices.get("amount") is not None:
        values.append(invoices["amount"])
        extra = [invoices["first"], invoices["last"], f"{invoices['sale_count']:,}".replace(",", ".")]
    return [*(_vnd(v) for v in values if v is not None), *extra]


DENIED_ANSWER = ("Tài khoản của anh/chị không có quyền xem doanh thu của doanh nghiệp trên hệ thống; vui lòng tự cung "
                 "cấp doanh thu hoặc nhờ kế toán/chủ doanh nghiệp hỏi.")


def denied_reply(view: dict) -> tuple[str, str]:
    """(answer, question) written by code for a user who may not see the revenue and gave no figure (feedback 15/11:
    only the denial, then what to give for a usual calculation; no legal explanation the user did not ask for)."""
    span = view["span"]
    also = list(view.get("also_asked", []))
    items = [PART_NAMES[f].format(span=span) for f in view["missing"] if f in ("revenue", "cost")]
    items += ['thu nhập khác, thu nhập được miễn thuế, lỗ được kết chuyển nếu có (không có thì ghi "không có")',
              *also]
    lines = "\n".join(f"- {item};" for item in items)[:-1] + "."
    question = (f"Nếu anh/chị muốn {'tính' if view['annual'] else 'tạm tính'} thuế TNDN {span} theo cách thông "
                f"thường, vui lòng cung cấp:\n{lines}\nNếu đã có sẵn thu nhập tính thuế {span} thì chỉ cần cung cấp "
                "số đó" + (f" cùng {'; '.join(a.split(' (')[0] for a in also)}" if also else "") + ".")
    return DENIED_ANSWER + "\n\n" + question, question
