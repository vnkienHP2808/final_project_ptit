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


def derivation(parts: dict, unclear: list[str], span: Span, invoices: dict | None) -> dict:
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
    for field in ("cost", *OPTIONAL):
        if field in values:
            view[field] = str(values[field])
    missing = [f for f in ("revenue", "cost") if f not in view or f in unclear]
    missing += [f for f in OPTIONAL if f in unclear]
    view["missing"] = missing
    view["assumed_zero"] = [f for f in OPTIONAL if f not in values and f not in unclear]
    view["approximate"] = any(p["approximate"] for p in parts.values())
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
    values = [view["revenue"]["amount"], view["cost"], *(view.get(f, "0") for f in OPTIONAL)]
    a, b, c, d, e = (format_vnd(abs(Decimal(v))) for v in values)
    return {"label": f"Xác định thu nhập tính thuế {view['span']}", "substituted": f"{a} − {b} + {c} − {d} − {e}",
            "result": _vnd(view["income"]), "source": source, "quote": None}


def derivation_lines(view: dict | None) -> list[str]:
    """The data lines for the agent about the taxable income of the span."""
    if not view:
        return []
    span = view["span"]
    lines = []
    if "income" in view:
        invoices = view.get("invoices") or {}
        count = f"{invoices.get('sale_count', 0):,}".replace(",", ".")
        revenue = (f"{format_vnd(Decimal(view['revenue']['amount']))} theo hóa đơn trên hệ thống ({count} hóa đơn "
                   f"bán, từ {invoices.get('first')} đến "
                   f"{invoices.get('last')}, đã trừ trả hàng và chiết khấu, chưa gồm VAT; nói rõ nguồn này và mời "
                   "người dùng sửa nếu khác)" if view["revenue"]["source"] == "erp_invoices"
                   else f"{format_vnd(Decimal(view['revenue']['amount']))} người dùng nêu")
        given = [f"{PART_NAMES[f]} {format_vnd(Decimal(view[f]))}" for f in OPTIONAL if f in view]
        lines.append(f"- Thu nhập tính thuế {span} tính bằng {FORMULA}: doanh thu {revenue}, chi phí được trừ do "
                     f"người dùng cung cấp {format_vnd(Decimal(view['cost']))}" + (f", {', '.join(given)}" if given
                                                                                  else "")
                     + ". Câu trả lời nêu từng số này và kết quả bước xác định thu nhập tính thuế, nói rõ phép tính "
                     "dùng chi phí được trừ người dùng cung cấp; khoản chi nào được trừ do kế toán xác định.")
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


def derivation_known(view: dict | None) -> list[str]:
    """Every figure of the derivation, accepted by the number check like the calculator's own."""
    if not view:
        return []
    values = [view.get("revenue", {}).get("amount"), *(view.get(f) for f in ("cost", *OPTIONAL, "income"))]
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
