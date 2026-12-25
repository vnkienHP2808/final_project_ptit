"""PIT a business declares for a period from its payroll totals (spec 2026-11-16 §5). Pure, no I/O.

The business withholds its employees' PIT and declares it by quarter (89/2026/TT-BTC Điều 22 khoản 1 điểm a: the
payer of salaries "thực hiện khai theo quý", whatever its VAT period; monthly or quarterly "cùng với kỳ khai thuế
giá trị gia tăng" applies to bonus shares and ESOP only, điểm d). The tax is the employees', not the business's
own. The amount is the sum the approved or paid payrolls withheld; draft payrolls are left out and said so.
"""

from decimal import Decimal

from app.modules.calculators.domain.period_common import (
    coverage,
    deadline,
    money,
    month_label,
    months_label,
    step,
)

# Readable by quotes.read_amount outside the brackets, {span} the period (as vat.MISSING)
MISSING = ["thuế TNCN đã khấu trừ khi trả các khoản thu nhập khác ngoài bảng lương {span} (nếu có)"]


def _final(month: dict) -> dict | None:
    return (month.get("payroll") or {}).get("final")


def compute_pit(figures: dict, months: list[str], span: str, inputs: dict | None = None) -> dict:
    """The PIT withheld in the months asked, as plain data (status computed | no_data). `inputs`: the PIT the user
    says was withheld outside the payroll (pit_other), added to the payroll's."""
    inputs = inputs or {}
    view = {"tax": "PIT", "span": span, "months": months, "steps": [], "assumptions": [], "missing": [],
            "amount": None, "filing": None}
    with_data, without, note = coverage(figures, months, lambda m: bool(_final(m)))
    drafts = [m for m in months if (figures["months"].get(m, {}).get("payroll") or {}).get("draft")]
    view["months_without_data"] = without
    assumptions = list(note)
    if drafts:
        assumptions.append(f"Bảng lương {months_label(drafts)} còn ở trạng thái nháp nên chưa được cộng.")
    if not with_data:
        return {**view, "status": "no_data", "assumptions": assumptions,
                "reason": f"Hệ thống không có bảng lương đã duyệt hoặc đã trả nào của {span}."}
    amounts = [Decimal(_final(figures["months"][m])["pit_amount"]) for m in with_data]
    employees = max(int(_final(figures["months"][m])["employees"]) for m in with_data)
    income = sum((Decimal(_final(figures["months"][m])["total_income"]) for m in with_data), Decimal(0))
    other = Decimal(inputs["pit_other"]["value"]) if "pit_other" in inputs else Decimal(0)
    amount = sum(amounts, Decimal(0)) + other
    parts = " + ".join(f"{money(a)} ({month_label(m)})" for a, m in zip(amounts, with_data, strict=True))
    if other:
        parts += f" + {money(other)} (ngoài bảng lương, người dùng nêu)"
    steps = [step("withheld", "Thuế TNCN đã khấu trừ của người lao động theo bảng lương", parts, money(amount),
                  "pit.salary_quarterly")]
    filing = {"quarterly": True, "deadline": deadline(months, True), "basis": "filing.deadline",
              "deadlines": [{"months": months_label(months), "deadline": deadline(months, True)}]}
    return {**view, "status": "computed", "steps": steps, "assumptions": assumptions,
            "missing": [] if "pit_other" in inputs else [m.format(span=span) for m in MISSING],
            "given": [k for k in ("pit_other",) if k in inputs],
            "user_figures": [money(other)] if "pit_other" in inputs else [],
            "amount": money(amount), "employees": employees, "total_income": money(income), "filing": filing,
            "months_with_data": [month_label(m) for m in with_data], "data_months": with_data,
            "covered": months_label(with_data)}
