"""The question set of scripts/eval_business_data.py, with the model played by the right reading of each question: the
code around it must then end at the figures the set expects. Free; it says nothing about how well a model reads."""

import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

from app.config import Settings
from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.business_catalog import FiguresQuestion, asks_tax
from app.modules.tax_qa.workflows.nodes import business_data as node
from app.shared.tracing import TraceContext

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location("eval_business_data", ROOT / "scripts" / "eval_business_data.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
DATA = json.loads((ROOT / "tests" / "eval" / "business_data.v2.json").read_text("utf-8"))
CASES = {c["id"]: c for c in DATA["cases"]}


def unit(name, **fields):
    return {"unit": name, **fields}


def month(number, **fields):
    return unit("month", month=number, **fields)


def quarter(number, **fields):
    return unit("quarter", quarter=number, **fields)


def ago(name, back):
    return unit(name, back=back)


def versus(period):
    return {"compare": "named", "compare_period": period}


NOV, OCT, Q3, YEAR = {"period": month(11)}, {"period": month(10)}, {"period": quarter(3)}, {"period": ago("year", 0)}
BEFORE, LAST_YEAR = {"compare": "previous"}, {"compare": "last_year"}
TOP = {"limit": 1}
READINGS = {
    "rev_01": ("revenue", NOV, LAST_YEAR), "rev_02": ("revenue", NOV),
    "rev_03": ("revenue", OCT, versus(month(9))), "rev_04": ("revenue", {"period": ago("month", 0)}),
    "rev_05": ("revenue", {"period": ago("month", 1)}, BEFORE), "rev_06": ("revenue", {"period": ago("day", 0)}),
    "rev_07": ("revenue", {"period": ago("day", 1)}, BEFORE), "rev_08": ("revenue", {"period": ago("week", 0)}, BEFORE),
    "rev_09": ("revenue", Q3, versus(quarter(2))), "rev_10": ("revenue", {"period": quarter(3, year=2026)}),
    "rev_11": ("revenue", YEAR), "rev_12": ("revenue", {"period": ago("year", 1)}),
    "rev_13": ("revenue", {"period": month(1, end_month=6)}), "rev_14": ("revenue", {"period": unit("day", count=7)}),
    "rev_15": ("revenue", {"period": unit("month", count=3)}),
    "rev_16": ("revenue", {"period": unit("day", day=1, month=11, end_day=14, end_month=11)}),
    "rev_17": ("revenue", {"period": unit("day", day=14, month=11)}),
    "rev_18": ("revenue", {"period": month(8, end_month=10)}), "rev_19": ("revenue", NOV),
    "rev_20": ("revenue", {"period": month(10, year_back=0)}, versus(month(10, year_back=1))), "rev_21": ("revenue",),
    "rev_22": ("revenue", OCT, LAST_YEAR), "rev_23": ("revenue", NOV, BEFORE),
    "rev_24": ("revenue", {"period": quarter(3, year_back=1)}), "rev_25": ("revenue", {"period": quarter(4)}),
    "not_01": ("revenue", NOV, {"product": "sữa TH"}), "not_02": ("revenue", OCT, {"category": "đồ uống"}),
    "not_04": ("revenue", NOV, {"payment": "transfer"}), "not_05": ("gross_profit", NOV),
    "sale_01": ("quantity_sold", NOV, TOP, {"by": "product"}),
    "sale_02": ("revenue", Q3, {"by": "product", "limit": 5}),
    "sale_03": ("quantity_sold", OCT, TOP, {"by": "product", "order": "lowest"}),
    "sale_04": ("revenue", NOV, {"by": "category"}), "sale_05": ("revenue", YEAR, TOP, {"by": "category"}),
    "sale_06": ("revenue", {"period": ago("week", 1), "by": "day"}), "sale_07": ("revenue", YEAR, TOP, {"by": "month"}),
    "sale_08": ("revenue", OCT, {"by": "payment"}), "sale_09": ("revenue", NOV, {"payment": "transfer"}),
    "sale_10": ("revenue", NOV, {"warehouse": "Thủ Đức"}), "sale_11": ("revenue", OCT, {"by": "warehouse"}),
    "sale_12": ("quantity_sold", {"period": ago("month", 1), "product": "Coca cola"}),
    "sale_13": ("gross_profit", NOV), "sale_14": ("gross_profit", Q3, TOP, {"by": "product"}),
    "sale_15": ("orders", {"period": ago("day", 1)}), "sale_16": ("average_order", NOV), "sale_17": ("returns", NOV),
    "sale_18": ("revenue gross_profit", OCT, versus(month(9))),
    "sale_19": ("revenue", BEFORE, TOP, {"by": "product", "order": "fall"}),
    "sale_20": ("revenue", OCT, versus(month(9)), TOP, {"by": "category", "order": "rise"}),
    "sale_21": ("revenue", Q3, versus(quarter(2)), {"product": "Mì Hảo Hảo"}),
    "sale_22": ("orders", NOV, TOP, {"by": "hour"}), "sale_23": ("revenue", OCT, TOP, {"by": "weekday"}),
    "sale_24": ("revenue", OCT, {"category": "banh keo"}), "sale_25": ("quantity_sold", NOV),
    "stock_01": ("stock_quantity", {"product": "Sữa TH"}), "stock_02": ("low_stock", {"by": "product"}),
    "stock_03": ("low_stock",), "stock_04": ("stock_value",), "stock_05": ("stock_quantity", {"by": "category"}),
    "stock_06": ("stock_quantity", {"product": "gạo ST25", "warehouse": "Quận 1"}),
    "stock_07": ("stock_quantity", TOP, {"by": "product"}), "stock_08": ("stock_quantity", {"product": "Omachi"}),
    "stock_09": ("stock_value",), "stock_10": ("low_stock", {"category": "Đồ uống"}),
    "stock_11": ("stock_quantity", OCT), "debt_01": ("supplier_debt",),
    "debt_02": ("supplier_debt", TOP, {"by": "supplier"}),
    "debt_03": ("supplier_debt", {"by": "supplier", "overdue": True}),
    "debt_04": ("supplier_debt", {"supplier": "An Phát"}), "debt_05": ("purchases", OCT),
    "debt_06": ("purchases", Q3, TOP, {"by": "supplier"}), "debt_07": ("purchases", NOV, versus(month(10))),
    "debt_08": ("supplier_debt", {"overdue": True}), "debt_09": ("supplier_debt", {"by": "supplier"}),
    "next_01": ("quantity_sold", OCT, TOP, {"by": "product"}), "next_02": ("revenue", NOV, {"by": "category"}),
    "next_03": ("supplier_debt", {"overdue": True}), "next_04": ("stock_quantity", {"product": "Vinamilk"}),
    "next_05": ("gross_profit", NOV),
}


def reading(case):
    base = {"kind": "figures", "measures": [], "by": "none", "order": "highest", "compare": "none", "overdue": False}
    if case["id"] in READINGS:
        measures, *parts = READINGS[case["id"]]
        return FiguresQuestion(**{**base, "measures": measures.split(), **{k: v for p in parts for k, v in p.items()}})
    if case["outcome"] == "cannot":
        return FiguresQuestion(**{**base, "kind": "missing", "missing": case["about"][0]})
    return FiguresQuestion(**{**base, "kind": "other"})


class Reads:
    def __init__(self, answer):
        self.answer = answer

    async def structured_completion(self, *args, **kwargs):
        return self.answer


class Everything:
    async def screen(self, question):
        return {"figures": True}


@pytest.mark.parametrize("case", CASES.values(), ids=list(CASES))
async def test_a_right_reading_ends_at_the_figures_the_set_expects(case, monkeypatch):
    monkeypatch.setattr(node, "vn_today", lambda: date.fromisoformat(DATA["today"]))
    settings = Settings(_env_file=None).model_copy(update={"tax_qa_business_data_enabled": True})

    def deps_for(erp):
        return TaxQADeps(gateway=Reads(reading(case)), retrieval=None, settings=settings, figures_reader=erp,
                         business_screen=Everything())

    got = await script.run_case(case, deps_for, TraceContext())
    assert script.wrong(case, got) == [], got


def test_every_figure_question_has_a_reading_and_none_is_taken_for_a_tax_question():
    figures = {c["id"] for c in CASES.values() if c["outcome"] == "answered"}
    assert figures <= set(READINGS) and set(READINGS) <= set(CASES)
    assert not [c["question"] for c in CASES.values() if c["outcome"] != "other" and asks_tax(c["question"])]


def test_a_wrong_reading_is_scored_wrong():
    got = {"outcome": "answered", "measures": ["revenue"], "by": "none", "order": "highest", "limit": None,
           "overdue": False, "payment": None, "filters": {}, "period": ["2026-11-01", "2026-11-30"], "compare": None}
    assert script.wrong(CASES["not_01"], got) == ["names"]  # the whole shop for one product
    assert script.wrong(CASES["rev_01"], got) == ["compare"]
    assert script.wrong(CASES["law_07"], got) == ["outcome"] == script.wrong(CASES["miss_01"], got)


def test_unanswered_questions_are_grouped_by_what_was_missing():
    spec = importlib.util.spec_from_file_location("unanswered", ROOT / "scripts" / "list_unanswered_figures.py")
    unanswered = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(unanswered)
    rows = [{"outcome": "cannot", "about": "customers", "question": "Khách nào?"}] * 2 + [
        {"outcome": "answered", "question": "Doanh thu?"}, {"outcome": "other"},
        {"outcome": "unread", "error": "LLMUnavailableError"}]
    assert {k: dict(v) for k, v in unanswered.grouped([json.dumps(r) for r in rows]).items()} == {
        ("cannot", "customers"): {"Khách nào?": 2}, ("unread", "LLMUnavailableError"): {"(không lưu câu)": 1}}
