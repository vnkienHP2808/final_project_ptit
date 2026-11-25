"""Shared pieces of the period VAT and PIT calculators (spec 2026-11-16 §5). Pure, no I/O."""

import calendar
from decimal import Decimal

from app.shared.money import format_vnd

QUARTERLY_LIMIT = Decimal(50) * 10 ** 9  # 89/2026/TT-BTC Điều 19 khoản 1 điểm b.1.1: "từ 50 tỷ đồng trở xuống"


def money(value) -> str:
    """"1.234 đồng", or "âm 1.234 đồng" for a negative amount."""
    amount = Decimal(value)
    return ("âm " + format_vnd(-amount)) if amount < 0 else format_vnd(amount)


def month_label(key: str) -> str:
    year, month = key.split("-")
    return f"tháng {int(month)}/{year}"


def months_label(keys: list[str]) -> str:
    """"tháng 9/2026", "tháng 8, 9/2026" (same year), else each month with its year."""
    if not keys:
        return ""
    years = {k[:4] for k in keys}
    if len(years) == 1:
        return f"tháng {', '.join(str(int(k[5:])) for k in keys)}/{keys[0][:4]}"
    return ", ".join(month_label(k) for k in keys)


def months_of(year: int, first: int, last: int) -> list[str]:
    return [f"{year}-{m:02d}" for m in range(first, last + 1)]


def total(figures: dict, months: list[str], key: str) -> Decimal:
    return sum((Decimal(figures["months"].get(m, {}).get(key, 0)) for m in months), Decimal(0))


def count(figures: dict, months: list[str], key: str) -> int:
    return sum(int(figures["months"].get(m, {}).get(key, 0)) for m in months)


def less(base: Decimal, base_label: str, parts: list[tuple[Decimal, str]]) -> str:
    """"A (x) − B (y)", leaving out every part that is 0 (feedback 16/11: "trừ 0 đồng" read as noise)."""
    return " − ".join([f"{money(base)} ({base_label})", *(f"{money(v)} ({label})" for v, label in parts if v)])


def deadline(months: list[str], quarterly: bool) -> str:
    """Filing deadline of the period that ends with the last month given (252/2026/NĐ-CP Điều 10): the last day of
    the first month of the next quarter when filed by quarter, else the 20th of the next month."""
    year, month = (int(p) for p in months[-1].split("-"))
    if quarterly:
        quarter_end = ((month - 1) // 3 + 1) * 3
        month, year = (quarter_end + 1, year) if quarter_end < 12 else (1, year + 1)
        return f"{calendar.monthrange(year, month)[1]:02d}/{month:02d}/{year}"
    month, year = (month + 1, year) if month < 12 else (1, year + 1)
    return f"20/{month:02d}/{year}"


def run_rate(figures: dict, with_data: list[str]) -> Decimal | None:
    """Sales of the months with data (VAT excluded, returns subtracted) scaled to twelve months: the business's
    current size, used when the prior year's revenue is unknown (feedback 16/11: 5,57 tỷ a month is ~67 tỷ a year,
    so "≤ 50 tỷ" was no fair assumption)."""
    if not with_data:
        return None
    sales = total(figures, with_data, "sales_revenue") - total(figures, with_data, "return_revenue")
    return (sales / len(with_data) * 12).quantize(Decimal(1))


def step(key: str, label: str, substituted: str, result: str, basis: str | None) -> dict:
    return {"key": key, "label": label, "substituted": substituted, "result": result, "basis": basis}


def coverage(figures: dict, months: list[str], has_data) -> tuple[list[str], list[str], list[str]]:
    """(months with data, months without, an assumption line for the months without) of the months asked."""
    with_data = [m for m in months if has_data(figures["months"].get(m, {}))]
    without = [m for m in months if m not in with_data]
    note = ([f"Hệ thống không có số liệu của {months_label(without)}; phép tính chỉ gồm {months_label(with_data)}."]
            if without and with_data else [])
    return with_data, without, note
