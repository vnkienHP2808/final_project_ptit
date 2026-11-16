"""Provisional CIT of a period with the ERP's deductible costs (spec 2026-11-16 §5)."""

from app.modules.tax_qa.domain.cit_income import (
    Span,
    derivation,
    derivation_known,
    derivation_lines,
    erp_costs,
    erp_derivation_notes,
)

Q3 = Span(2026, (7, 9))
FIGURES = {"months": {
    "2026-08": {"cogs": "188554000.00", "payroll": {"final": {"total_income": "628247123.00"}}},
    "2026-09": {"cogs": "182390000.00", "payroll": {"final": {"total_income": "638451449.00"},
                                                    "draft": {"total_income": "1"}}},
}}
INVOICES = {"amount": "494728200", "sale_count": 726, "return_count": 14, "first": "01/08/2026",
            "last": "30/09/2026", "partial": True, "used": True, "year": 2026}


def test_costs_are_cost_of_goods_sold_plus_approved_payroll_and_name_the_months_without_data():
    costs = erp_costs(FIGURES, Q3)
    assert costs == {"amount": "1637642572", "cogs": "370944000", "payroll": "1266698572",
                     "months_without_data": ["tháng 7/2026"], "insurance_base": "0", "cogs_basis": "current_cost"}
    assert erp_costs({"months": {}}, Q3) is None and erp_costs(None, Q3) is None


def test_the_erp_costs_complete_the_taxable_income_and_say_what_they_leave_out():
    view = derivation({}, [], Q3, INVOICES, erp_costs(FIGURES, Q3))
    assert view["missing"] == [] and view["income"] == str(494728200 - 1637642572)
    assert view["approximate"] is True
    lines = derivation_lines(view)
    # feedback 16/11 (answer too long): one data line, one statement; the source and assumptions are code's notes
    assert len(lines) == 1 and "chi phí được trừ 1.637.642.572 đồng (giá vốn hàng bán 370.944.000 đồng" in lines[0]
    assert "MỘT statement" in lines[0] and "= âm 1.142.914.372 đồng" in lines[0]
    notes = "\n".join(erp_derivation_notes(view))
    assert "494.728.200 đồng lấy theo 726 hóa đơn" in notes and "tháng 7/2026" in notes
    assert "coi bằng 0" in notes and "tạm tính theo thu nhập quý 3/2026" in notes
    assert "tháng 7/2026" not in "\n".join(erp_derivation_notes(view, months_shown=True))
    assert "370.944.000 đồng" in "\n".join(derivation_known(view))


def test_the_users_own_cost_figure_wins():
    parts = {"cost": {"value": "100000000", "approximate": False, "hypothetical": False}}
    view = derivation(parts, [], Q3, INVOICES, erp_costs(FIGURES, Q3))
    assert view["cost"] == "100000000" and "cost_erp" not in view
    assert "do người dùng cung cấp" in "\n".join(derivation_lines(view))


def test_without_erp_costs_the_cost_is_still_asked():
    assert derivation({}, [], Q3, INVOICES)["missing"] == ["cost"]


def test_without_prior_year_revenue_each_rate_row_gives_one_case_on_its_stated_condition():
    """Spec 2026-11-16 §5: "tính luôn với giả định" — the calculator computes the amount per rate row."""
    from app.modules.calculators.domain.cit import evaluate_cit
    from app.modules.calculators.domain.rules import RATE_PREFIX
    from app.modules.tax_qa.domain.cit_income import scenario_facts, scenario_lines, tier_scenarios
    from tests.unit.cit_rule_fixtures import fact, rules

    tiers = [{"rate": str(r.value), "revenue_min_exclusive": r.conditions.get("revenue_min_exclusive"),
              "revenue_max": r.conditions.get("revenue_max"), "not_for": r.conditions.get("not_for", [])}
             for r in rules() if r.rule_key.startswith(RATE_PREFIX)]
    income = {**fact("taxable_income", "", "năm 2026"), "fact_id": "derived:ti", "amount": "759925897",
              "bound": "exact", "source": "derived", "quote": ""}
    cases = tier_scenarios(tiers, 2025)
    assert [c["rate"] for c in cases] == ["0.15", "0.17", "0.20"]
    assert cases[0]["unrelated"] and not cases[2]["unrelated"]
    amounts = [evaluate_cit([income, *scenario_facts(c, 2025)], 2026, rules()).amount for c in cases]
    assert [int(a) for a in amounts] == [113988885, 129187402, 151985179]
    view = {"tax_year": 2026, "rate_scenarios": [{**c, "rate_text": "15%", "amount": "113.988.885 đồng",
                                                 "substituted": "759.925.897 đồng × 15%", "source": "C3"}
                                                for c in cases[:1]]}
    lines = "\n".join(scenario_lines(view))
    assert "năm 2025" in lines and "113.988.885 đồng [C3]" in lines and "quan hệ liên kết" in lines


def test_the_income_step_leaves_out_parts_that_are_zero():
    from app.modules.tax_qa.domain.cit_income import derivation_step

    view = derivation({}, [], Q3, INVOICES, erp_costs(FIGURES, Q3))
    assert derivation_step(view, "C1")["substituted"] == "494.728.200 đồng − 1.637.642.572 đồng"
