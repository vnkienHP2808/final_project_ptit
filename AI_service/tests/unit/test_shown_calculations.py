"""A figure the agent computes stays only when it shows the calculation and code gets the same result."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.tax_qa.domain.cit_calculation import amount_asked, cit_applies
from app.modules.tax_qa.domain.period_tax import period_requested
from app.modules.tax_qa.domain.shown_calculations import (
    assumed_amounts,
    computed_amounts,
    spelled_out,
    table_amounts,
)
from app.modules.tax_qa.workflows.agent_answer import AgentTurn, verify_statements
from app.modules.tax_qa.workflows.nodes.agent import date_line, recomputed_line, show_the_sum

M = Decimal(10**6)


@pytest.mark.parametrize("text, given, sources, expected", [
    ("90 triệu đồng − 70 triệu đồng − 5 triệu đồng = 15 triệu đồng", {90 * M, 70 * M, 5 * M}, "", {15 * M}),
    ("50 − 40 − 30 = −20 triệu đồng", {50 * M, 40 * M, 30 * M}, "", {20 * M}),
    ("6 triệu đồng × 10% = 600.000 đồng", {6 * M}, "khấu trừ 10%", {Decimal(600000)}),
    ("200 triệu đồng × 0,03% × 15 ngày = 900.000 đồng", {200 * M}, "0,03%/ngày, chậm 15 ngày", {Decimal(900000)}),
    ("7 triệu đồng × 5% + 2 triệu đồng × 10% = 0,55 triệu đồng", {7 * M, 2 * M}, "5% 10%", {Decimal(550000)}),
    ("24 triệu đồng : 12 tháng = 2 triệu đồng", {24 * M}, "", {2 * M}),
    ("10 triệu đồng : 3 người = 3,33 triệu đồng", {10 * M}, "3 người", {Decimal(3330000)}),  # as precise as written
    ("90 triệu đồng − 70 triệu đồng = 25 triệu đồng", {90 * M, 70 * M}, "", set()),  # wrong result
    ("90 triệu đồng − 60 triệu đồng = 30 triệu đồng", {90 * M}, "", set()),  # 60 triệu comes from nowhere
    ("6 triệu đồng × 20% = 1,2 triệu đồng", {6 * M}, "khấu trừ 10%", set()),  # so does the rate
    ("Công ty nộp 25 triệu đồng.", {90 * M}, "", set()),  # no calculation shown
])
def test_only_a_grounded_and_right_calculation_gives_an_amount(text, given, sources, expected):
    assert computed_amounts(text, given, sources) == expected


CHUNKS = [{"label": "C1", "quotes": ["Số thuế phải nộp bằng thuế đầu ra trừ thuế đầu vào được khấu trừ."]}]
QUESTION = "Đầu ra 90 triệu, đầu vào 70 triệu thì nộp bao nhiêu?"


def checked(*texts):
    evidence = [{"label": "C1", "quote_index": 1}]
    turn = AgentTurn.model_validate({
        "cases": [], "searches": [], "statements": [{"text": t, "evidence": evidence} for t in texts],
        "clarification": None, "clarification_field": None, "clarification_options": [], "missing": []})
    kept, dropped = verify_statements(turn, CHUNKS, QUESTION)
    return [k["text"] for k in kept], [d["reason"] for d in dropped]


def test_a_shown_result_is_kept_and_later_statements_may_use_it():
    texts = ("90 triệu đồng − 70 triệu đồng = 20 triệu đồng.", "Công ty nộp 20 triệu đồng.")
    assert checked(*texts) == (list(texts), [])


@pytest.mark.parametrize("text", ["Công ty nộp 20 triệu đồng.", "90 triệu đồng − 70 triệu đồng = 30 triệu đồng.",
                                  "70 triệu đồng − 90 triệu đồng = -30 triệu đồng."])
def test_a_bare_or_wrong_result_is_still_dropped(text):
    assert checked(text) == ([], ["amount_not_in_quotes"])


def test_a_level_the_law_sets_is_not_a_tax_amount_of_the_period():
    state = {"question": "Mức miễn thuế TNCN năm 2025 là bao nhiêu?", "on_date": date(2026, 12, 1)}
    assert period_requested({**state, "request_units": [{"requested_kinds": ["rate_or_threshold"]}]}) is None
    asked = {**state, "question": "Năm 2025 phải nộp bao nhiêu thuế TNCN?"}
    assert period_requested({**asked, "request_units": [{"requested_kinds": ["monetary_amount"]}]})
    assert period_requested(asked)  # nothing classified: the words decide, as before


def test_the_agent_is_told_every_day_a_question_names():
    one = {"question": "Giao hàng ngày 05/01/2031?", "on_date": date(2031, 1, 5)}
    assert date_line(one) == "2031-01-05"
    two = {"question": "Giao ngày 05/01/2031 và 30/12/2030?", "on_date": date(2030, 12, 30)}
    assert date_line(two).startswith("2030-12-30") and date_line(two).endswith("30/12/2030, 05/01/2031")


def test_a_total_of_the_shown_results_needs_no_equation_of_its_own():
    text = "6 triệu đồng × 5% = 0,3 triệu đồng; 4 triệu đồng × 10% = 0,4 triệu đồng; tổng cộng 0,7 triệu đồng."
    assert Decimal(700000) in computed_amounts(text, {6 * M, 4 * M}, "5% 10%")


def test_the_revision_is_told_which_figure_lacks_a_calculation():
    note = show_the_sum({"amounts": [15000000]})
    assert "15.000.000 đồng" in note


TABLE = "Biểu phí như sau: Bậc | Phần doanh thu (triệu đồng) | Mức (%) 1 | Đến 15 | 2 2 | Trên 15 đến 40 | 4"


def test_a_figure_of_a_table_takes_the_unit_of_its_heading():
    assert {15 * M, 40 * M} <= table_amounts(TABLE)
    assert table_amounts("Phạt từ 15 đến 40 (triệu đồng)") == set()  # no table
    assert table_amounts("Bậc | Mức 1 | Đến 15") == set()  # no unit


def test_a_question_classified_as_a_deadline_never_opens_the_income_tax_calculator():
    state = {"question": "Khoản lỗ này chuyển đến năm nào?", "tax_type": "CIT", "on_date": date(2031, 5, 1)}
    unit = {"query": "Khoản lỗ năm 2030 chuyển đến năm nào khi tính thuế thu nhập doanh nghiệp năm 2031"}
    assert not amount_asked({**state, "request_units": [{**unit, "requested_kinds": ["deadline"]}]})
    asked = {**state, "question": "Tính thuế thu nhập doanh nghiệp phải nộp năm 2031 là bao nhiêu?"}
    amount = {"query": asked["question"], "requested_kinds": ["monetary_amount"]}
    assert amount_asked({**asked, "request_units": [amount]})
    assert amount_asked(asked)  # nothing classified: the words decide, as before


@pytest.mark.parametrize("text, given, sources, expected", [
    # words between a figure and its operator, or before the equals sign
    ("80 triệu đồng giá trị lô hàng × 3% = 2,4 triệu đồng", {80 * M}, "mức 3%", {Decimal(2400000)}),
    ("80 triệu đồng × 3% giá trị lô hàng = 2,4 triệu đồng", {80 * M}, "mức 3%", {Decimal(2400000)}),
    ("80 triệu đồng giá trị lô hàng × 3% = 2,9 triệu đồng", {80 * M}, "mức 3%", set()),  # wrong result
    ("80 triệu đồng giá trị lô hàng × 4% = 3,2 triệu đồng", {80 * M}, "mức 3%", set()),  # a rate nobody gave
    # a colon after words opens a list, it does not divide
    ("Với 80 triệu đồng thì tính như sau: 60 triệu đồng × 3% = 1,8 triệu đồng", {80 * M, 60 * M}, "3%",
     {Decimal(1800000)}),
    # the slice of an amount that falls in one band: 27 − 15 = 12
    ("12 triệu đồng × 4% = 480.000 đồng", {27 * M, 15 * M}, "4%", {12 * M, Decimal(480000)}),
    ("13 triệu đồng × 4% = 520.000 đồng", {27 * M, 15 * M}, "4%", set()),  # no such slice
    ("12 triệu đồng + 15 triệu đồng = 27 triệu đồng", {28 * M, 15 * M}, "", set()),  # only before a rate
])
def test_a_calculation_written_in_a_sentence_is_read(text, given, sources, expected):
    assert computed_amounts(text, given, sources) == expected


def test_a_band_starts_from_a_result_shown_just_before():
    text = ("Thu nhập tính thuế: 35 triệu đồng − 8 triệu đồng = 27 triệu đồng. "
            "Bậc 1: 15 triệu đồng × 2% = 300.000 đồng. "
            "Bậc 2: 12 triệu đồng × 4% = 480.000 đồng. Tổng: 300.000 đồng + 480.000 đồng = 780.000 đồng.")
    assert Decimal(780000) in computed_amounts(text, {35 * M, 8 * M, 15 * M}, "2% 4%")


@pytest.mark.parametrize("question, amount", [
    ("ban hang dc 650tr thi sao", 650 * M), ("mua may 1tr5", Decimal(1500000)), ("ship 45k", Decimal(45000)),
    ("doanh thu 2ty", 2000 * M), ("thu 70 trieu", 70 * M), ("bán được 650 triệu", 650 * M),
])
def test_money_the_user_writes_in_shorthand_is_a_given_amount(question, amount):
    turn = AgentTurn.model_validate({"cases": [], "searches": [], "clarification": None, "clarification_field": None,
                                     "clarification_options": [], "missing": [], "statements": [
        {"text": f"Với {int(amount):,} đồng thì áp dụng quy định này.".replace(",", "."),
         "evidence": [{"label": "C1", "quote_index": 1}]}]})
    kept, dropped = verify_statements(turn, [{"label": "C1", "quotes": ["Quy định này áp dụng cho cơ sở."]}], question)
    assert kept and not dropped


def test_a_label_or_a_weight_is_not_money_shorthand():
    for text in ("mẫu 05tra cứu", "5 kg", "quý 3", "điểm 2b"):
        assert spelled_out(text) == text


def test_a_month_named_as_a_fact_does_not_open_the_income_tax_calculator():
    state = {"question": "Công ty đổi trụ sở tháng 5/2031, có mất ưu đãi thuế TNDN không?", "tax_type": "CIT",
             "on_date": date(2031, 6, 1)}
    unit = {"query": state["question"], "tax_type": "CIT"}
    assert not cit_applies({**state, "request_units": [{**unit, "requested_kinds": ["eligibility"]}]})
    assert cit_applies({**state, "request_units": [{**unit, "requested_kinds": ["monetary_amount"]}]})
    assert cit_applies(state)  # nothing classified: as before


@pytest.mark.parametrize("text, sources, expected", [
    ("Ví dụ, giả sử cửa hàng thu 9 triệu đồng và chi 6 triệu đồng: 9 triệu đồng − 6 triệu đồng = 3 triệu đồng.", "",
     {9 * M, 6 * M, 3 * M}),
    ("Giả sử giá bán 40 triệu đồng × 7% = 2,8 triệu đồng.", "mức 7%", {40 * M, Decimal(2800000)}),
    ("Giả sử giá bán 40 triệu đồng × 7% = 2,8 triệu đồng.", "mức 3%", set()),  # an assumed rate is not a rate
    ("Giả sử cửa hàng thu 9 triệu đồng: 9 triệu đồng − 6 triệu đồng = 4 triệu đồng.", "", set()),  # wrong
    ("Cửa hàng thu 9 triệu đồng: 9 triệu đồng − 6 triệu đồng = 3 triệu đồng.", "", set()),  # not marked as assumed
    ("Tiền phạt 9 triệu đồng − 6 triệu đồng = 3 triệu đồng. Giả sử nộp đúng hạn thì khác.", "", set()),  # before it
])
def test_the_figures_of_a_marked_example_need_no_source_but_its_rates_do(text, sources, expected):
    assert computed_amounts(text, set(), sources) == expected


def test_an_amount_beside_the_example_still_needs_a_source():
    text = "Giả sử thu 9 triệu đồng − 6 triệu đồng = 3 triệu đồng; mức phạt là 55 triệu đồng."
    assert 55 * M not in computed_amounts(text, set(), "")


def test_a_conclusion_may_stand_before_its_calculation():
    texts = ("Công ty nộp 20 triệu đồng.", "90 triệu đồng − 70 triệu đồng = 20 triệu đồng.")
    assert checked(*texts) == (list(texts), [])


@pytest.mark.parametrize("calculation", [
    "90 triệu đồng − 70 triệu đồng = 20 triệu đồng, phạt 8 triệu đồng.",  # dropped for the fine: it proves nothing
    "90 triệu đồng − 70 triệu đồng = 25 triệu đồng.",  # wrong
])
def test_a_conclusion_does_not_rest_on_a_dropped_calculation(calculation):
    assert checked("Công ty nộp 20 triệu đồng.", calculation) == ([], ["amount_not_in_quotes"] * 2)


def test_two_bare_conclusions_do_not_prove_each_other():
    assert checked("Công ty nộp 20 triệu đồng.", "Vậy số phải nộp là 20 triệu đồng.")[0] == []


def turn_of(*texts):
    return AgentTurn.model_validate({
        "cases": [], "searches": [], "clarification": None, "clarification_field": None, "clarification_options": [],
        "missing": [], "statements": [{"text": t, "evidence": [{"label": "C1", "quote_index": 1}]} for t in texts]})


def test_a_revision_may_repeat_a_result_the_draft_calculated():
    draft = turn_of("90 triệu đồng − 70 triệu đồng = 20 triệu đồng.", "Phạt 8 triệu đồng.")
    kept, dropped = verify_statements(turn_of("Công ty nộp 20 triệu đồng.", "Công ty bị phạt 8 triệu đồng."),
                                      CHUNKS, QUESTION, earlier=draft)
    assert [k["text"] for k in kept] == ["Công ty nộp 20 triệu đồng."]
    assert [d["amounts"] for d in dropped] == [[8000000]]


def test_a_zero_term_needs_no_source_but_a_zero_result_does():
    text = "90 triệu đồng − 0 đồng hàng trả lại − 70 triệu đồng = 20 triệu đồng."
    assert checked(text) == ([text], [])
    assert checked("Công ty nộp 0 đồng.") == ([], ["amount_not_in_quotes"])
    assert checked("Số thuế phải nộp – 0 đồng.") == ([], ["amount_not_in_quotes"])


@pytest.mark.parametrize("text, expected", [
    ("Giả sử cửa hàng mua quạt giá 9 triệu đồng, phí giao 2 triệu đồng, thì cả hai khoản đều ghi nhận.",
     {9 * M, 2 * M}),
    ("Cửa hàng mua quạt giá 9 triệu đồng thì ghi nhận.", set()),  # not marked as an example
    ("Giả sử mua quạt từ 9 triệu đồng thì phải chuyển khoản.", set()),  # a level of the law
    ("Giả sử mua quạt, ngưỡng 9 triệu đồng, thì phải chuyển khoản.", set()),
    ("Giả sử doanh thu 9 triệu đồng, thuế phải nộp 2 triệu đồng.", {9 * M}),  # an outcome is calculated
    ("Giả sử doanh thu 9 triệu đồng, thuế 7% là 2 triệu đồng.", {9 * M}),
    ("Giả sử cửa hàng mua quạt thì bị phạt 2 triệu đồng.", set()),  # after "thì"
    ("Giả sử cửa hàng thu 9 triệu đồng: 9 triệu đồng − 6 triệu đồng = 4 triệu đồng.", {9 * M}),
])
def test_only_what_an_example_assumes_needs_no_source(text, expected):
    assert assumed_amounts(text) == expected


def test_an_example_without_arithmetic_is_kept_and_its_figures_stay_inside_it():
    example = "Giả sử cửa hàng trả phí giao 2 triệu đồng thì 2 triệu đồng đó được ghi nhận."
    assert checked(example) == ([example], [])
    assert checked(example, "Cửa hàng được trả lại 2 triệu đồng.")[1] == ["amount_not_in_quotes"]


def test_the_whole_of_an_amount_needs_no_rate_in_the_source():
    assert computed_amounts("90 triệu đồng × 100% = 90 triệu đồng", {90 * M}, "") == {90 * M}


def test_the_checker_is_told_which_figures_code_worked_out():
    kept, _ = verify_statements(turn_of("Công ty nộp 20 triệu đồng.", "90 triệu đồng − 70 triệu đồng = 20 triệu đồng.",
                                        "Đầu ra là 90 triệu đồng."), CHUNKS, QUESTION)
    assert [k["recomputed"] for k in kept] == [[20000000], [20000000], []]
    assert "20.000.000 đồng" in recomputed_line(kept[0])
    assert recomputed_line(kept[2]) == ""  # a figure the user gave is not one code worked out
