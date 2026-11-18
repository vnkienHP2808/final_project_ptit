"""Every figure the "cần bổ sung" block asks for can be answered in its own words (feedback 16/11, "Điền vào ô chat").

The frontend's fill template (buildFillTemplate in frontend answer-groups.ts) keeps one line per tax-prefixed item:
the item without its bracketed examples and its ", để …" purpose, then ": " and the user's figure. Code must read
that line back with the same allow-list reader it uses for any user figure, for the period the answer was about;
live 16/11 the block's own wording ("không nhập qua", "số BHXH", "trong kỳ", a bare "0") was refused.
"""

import re

import pytest

from app.modules.calculators.domain import pit, vat
from app.modules.calculators.domain.quotes import read_amount
from app.modules.tax_qa.domain.period_tax import period_clarification

TOPIC = re.compile(r"^\s*(Thuế\s+[A-ZĐ]{2,6})\s*:\s*")


def fill_line(item: str) -> str:
    """The template line the frontend builds for one item, before the user types the figure."""
    m = TOPIC.match(item)
    name = re.sub(r"\s*\([^)]*\)", "", item[m.end():] if m else item)
    name = re.sub(r",\s*để\s.*$", "", name).strip()
    return f"{m.group(1)}: {name}: " if m else f"{name}: "


def read_back(item: str, field: str, figure: str = "25.000.000 đồng"):
    line = fill_line(item) + figure
    # the conversation fact quotes the line with or without its "Thuế X:" prefix
    with_prefix = read_amount(line, field, 2026, months=True)
    without = read_amount(TOPIC.sub("", line), field, 2026, months=True)
    assert (with_prefix is None) == (without is None), line
    return with_prefix


@pytest.mark.parametrize("span, months", [("quý 3/2026", (7, 9)), ("tháng 9/2026", (9, 9))])
def test_vat_and_pit_items_read_back_for_the_period_asked(span, months):
    items = {"vat_input_other": vat.MISSING["vat_input_other"].format(span=span),
             "pit_other": pit.MISSING[0].format(span=span)}
    for field, text in items.items():
        amount = read_back(text, field)
        assert amount is not None, (field, fill_line(text))
        assert amount.value == 25_000_000 and amount.months == months, field
        assert span in fill_line(text)  # the fact's period is within its quote


def test_carried_credit_reads_back_and_a_bare_zero_is_none():
    text = vat.MISSING["vat_carried"].format(span="quý 3/2026")
    assert read_back(text, "vat_carried").value == 25_000_000
    assert read_back(text, "vat_carried", "0").value == 0
    # a zero needs no unit, any other number still does
    assert read_amount(fill_line(text) + "5", "vat_carried", 2026, months=True) is None


def test_period_answer_items_read_back():
    view = {"taxes": {"VAT": {"missing": [m.format(span="quý 3/2026") for m in vat.MISSING.values()]},
                      "PIT": {"missing": [m.format(span="quý 3/2026") for m in pit.MISSING]}}}
    cit_view = {"tax_year": 2026, "rate_scenarios": [{}],
                "income_derivation": {"span": "quý 3/2026", "cost_erp": {"insurance_base": "410000000"}}}
    text = period_clarification(view, cit_view, {"business_type": "Công ty TNHH", "industry": "Bán lẻ"})
    items = [line[2:].rstrip(";.") for line in text.splitlines() if line.startswith("- ")]
    fields = {"đầu vào": "vat_input_other", "kỳ trước": "vat_carried", "ngoài bảng lương": "pit_other",
              "BHXH": "employer_insurance", "chi phí được trừ": "cost", "doanh thu": "revenue"}
    read = {}
    for item in items:
        field = next((f for k, f in fields.items() if k in item), None)
        if field is None:
            assert "công ty con" in item  # the one yes/no question
            continue
        figure = "70 tỷ đồng" if field == "revenue" else "25.000.000 đồng"
        read[field] = read_back(item, field, figure)
        assert read[field] is not None, (field, fill_line(item))
    assert set(read) == set(fields.values())
    assert read["employer_insurance"].months == read["cost"].months == (7, 9)
    assert read["revenue"].years == frozenset({2025})
