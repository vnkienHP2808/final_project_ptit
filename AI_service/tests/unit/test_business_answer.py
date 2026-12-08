"""The answers of the store-figures flow, written by code from the rows read (spec 2026-12-08-store-figures-design)."""

from datetime import date
from decimal import Decimal

from app.modules.tax_qa.domain.business_answer import (
    CANNOT,
    EMPTY,
    Comparison,
    PeriodFigures,
    Scope,
    cannot,
    debt_answer,
    low_stock_answer,
    not_found,
    period_answer,
    scope_of,
    split_by,
    stock_answer,
)
from app.modules.tax_qa.domain.business_periods import Period, align, resolve

TODAY = date(2026, 12, 7)
FIRST = date(2026, 8, 1)
STOPS = "Hóa đơn cuối cùng của tháng 11/2026 là ngày 14/11/2026. Nếu còn hóa đơn chưa nhập thì số trên còn thiếu."


def month(number, year=2026):
    return resolve(Period(unit="month", month=number, year=year), TODAY)


def sold(revenue=0, total=0, sales=0, key=0, label=None, **more):
    return {**EMPTY, "key": key, "label": label, "revenue": Decimal(revenue), "total": Decimal(total), "sales": sales,
            **{k: Decimal(v) if isinstance(v, str) else v for k, v in more.items()}}


# the real totals of `erp`
NOVEMBER = sold("111674550.00", "120738885.25", 164, returns=3, quantity="2048.000", cost="83721000", cost_today=True,
                sale_total="120851745.25", return_total="112860.00")
OCTOBER_14 = sold("117849125.00", "127465010.25", 169)
LAST = {9: date(2026, 9, 30), 10: date(2026, 10, 31), 11: date(2026, 11, 14)}


def figures(span=None, total=NOVEMBER, measures=("revenue",), last_day=LAST[11], source="sales", **more):
    return PeriodFigures(source=source, measures=list(measures), span=span or month(11), first_day=FIRST,
                         last_day=last_day, total=total, **more)


def compared(how, a, last_a, b, last_b, row_a=None, row_b=None, groups_a=(), groups_b=()):
    return Comparison(how, b, align(a, last_a, b, last_b, FIRST, TODAY), row_a or EMPTY, row_b or EMPTY,
                      list(groups_a), list(groups_b))


# --------------------------------------------------------------------------- one figure of a period

def test_the_question_of_07_12_gets_the_answer_of_its_spec():
    answer, caveats = period_answer(figures(comparisons=[
        compared("last_year", month(11), LAST[11], month(11, 2025), None),
        compared("previous", month(11), LAST[11], month(10), LAST[10], NOVEMBER, OCTOBER_14)]), Scope(), TODAY)
    assert answer == (
        "Doanh thu tháng 11/2026 là **111.674.550 đồng** chưa VAT (120.738.885 đồng gồm VAT, là số trên trang Tổng "
        "quan).\n\n"
        "Chưa so được với cùng kỳ năm trước (tháng 11/2025), vì hệ thống chỉ có hóa đơn từ 01/08/2026. So với 14 ngày "
        "đầu tháng 10/2026 thì **giảm 6.174.575 đồng (5,2%)**.\n\n"
        "| | 01–14/11/2026 | 01–14/10/2026 |\n"
        "|---|---|---|\n"
        "| Doanh thu chưa VAT | 111.674.550 | 117.849.125 |\n"
        "| Doanh thu gồm VAT | 120.738.885 | 127.465.010 |\n"
        "| Số đơn bán | 164 | 169 |")
    assert caveats == [STOPS]


def test_each_figure_says_what_it_is():
    def says(measure):
        return period_answer(figures(measures=[measure]), Scope(), TODAY)

    profit, caveats = says("gross_profit")
    assert profit == ("Lãi gộp tháng 11/2026 là **27.953.550 đồng**, bằng 25,0% doanh thu: 111.674.550 đồng doanh thu "
                      "chưa VAT trừ 83.721.000 đồng giá vốn.")
    assert "Giá vốn lấy theo giá vốn hiện tại" in caveats[0] and "chưa trừ lương" in caveats[0]
    assert says("quantity_sold")[0] == "Số lượng bán tháng 11/2026 là **2.048 sản phẩm**, đã trừ hàng trả lại."
    assert says("orders")[0] == "Số đơn bán tháng 11/2026 là **164**."
    assert says("average_order")[0] == ("Trung bình một đơn tháng 11/2026 là **736.901 đồng** gồm VAT, tính trên 164 "
                                        "đơn bán.")
    assert says("returns")[0] == "Hàng trả lại tháng 11/2026: **3 đơn**, tiền hàng **112.860 đồng** gồm VAT."


def test_the_cost_at_the_time_of_sale_is_not_called_todays():
    caveats = period_answer(figures(total={**NOVEMBER, "cost_today": False}, measures=["gross_profit"]), Scope(),
                            TODAY)[1]
    assert not any("giá vốn hiện tại" in c for c in caveats) and "chưa trừ lương" in caveats[0]


def test_several_figures_are_compared_together():
    october, september = month(10), month(9)
    a, b = sold(300, 324, 3, cost="200"), sold(200, 216, 2, cost="150")
    answer, _ = period_answer(figures(october, a, ["revenue", "gross_profit"], LAST[10], comparisons=[
        compared("named", october, LAST[10], september, LAST[9], a, b)]), Scope(), TODAY)
    assert "So với tháng 9/2026 thì doanh thu **tăng 100 đồng (50,0%)**; lãi gộp **tăng 50 đồng (100,0%)**." in answer
    assert "| | tháng 10/2026 | tháng 9/2026 |" in answer and "| Lãi gộp | 100 | 50 |" in answer


def test_the_whole_period_comes_before_the_days_compared():
    october, november = month(10), month(11)
    whole, part = sold(3100, 3348, 31), sold(1400, 1512, 14)
    answer, caveats = period_answer(figures(october, whole, last_day=LAST[10], comparisons=[
        compared("named", october, LAST[10], november, LAST[11], part, part)]), Scope(), TODAY)
    assert "là **3.100 đồng** chưa VAT" in answer
    assert "Tính 14 ngày đầu mỗi kỳ, so với tháng 11/2026 thì bằng nhau." in answer and caveats == [STOPS]


def test_no_percentage_against_zero_or_less():
    october, september = month(10), month(9)
    for before in (EMPTY, sold(-5000, -5400)):
        answer = period_answer(figures(october, sold(100, 108, 1), last_day=LAST[10], comparisons=[
            compared("previous", october, LAST[10], september, LAST[9], sold(100, 108, 1), before)]), Scope(), TODAY)[0]
        assert "**tăng " in answer and "%" not in answer


def test_a_running_month_says_until_when_and_an_assumed_one_says_so():
    answer, caveats = period_answer(figures(month(12), sold(700, 756, 7, returns=1), last_day=TODAY, assumed=True),
                                    Scope(), TODAY)
    assert answer.startswith("Doanh thu tháng 12/2026 (tính đến 07/12/2026) là **700 đồng**")
    assert "Kỳ này có 7 đơn bán và 1 đơn trả lại." in answer
    assert caveats == ['Câu hỏi chưa nêu kỳ nên em lấy tháng này. Anh/chị có thể hỏi kỳ khác, ví dụ "doanh thu tháng '
                       '11".']


def test_periods_without_data_say_why():
    def says(span, last_day=None, first_day=FIRST, scope=None, **more):
        facts = {**figures(span, None, last_day=last_day, **more).__dict__, "first_day": first_day}
        return period_answer(PeriodFigures(**facts), scope or Scope(), TODAY)[0]

    assert says(month(7)) == "Hệ thống chưa có số liệu của tháng 7/2026: hóa đơn đầu tiên là ngày 01/08/2026."
    assert says(month(10)) == "Trên hệ thống không có hóa đơn bán hàng nào của tháng 10/2026."
    assert says(month(10), source="purchases") == "Trên hệ thống không có phiếu nhập hàng nào của tháng 10/2026."
    assert says(month(10), first_day=None) == "Hệ thống chưa có hóa đơn bán hàng nào."
    assert says(month(1, 2027)).startswith("Chưa có số liệu của tháng 1/2027 vì kỳ này chưa tới.")
    assert says(month(10), LAST[10], scope=Scope(" của Mì Hảo Hảo")) == (
        "Trong tháng 10/2026 không có đơn bán nào của Mì Hảo Hảo.")


# --------------------------------------------------------------------------- a part of the shop

PRODUCTS = [{"id": 1, "product_id": 10, "name": "Mì Hảo Hảo", "unit": "gói"},
            {"id": 2, "product_id": 11, "name": "Sữa chua", "unit": "hộp"},
            {"id": 3, "product_id": 12, "name": "Sữa tắm", "unit": "chai"}]


def test_a_part_is_named_and_never_called_the_dashboards_figure():
    scope = scope_of({"product": PRODUCTS[:1], "warehouse": [{"id": 5, "name": "Quận 1"}]},
                     {"product": "hảo hảo", "warehouse": "quận 1"}, "TRANSFER", PRODUCTS)
    assert scope.phrase == " của Mì Hảo Hảo tại Quận 1 trả bằng chuyển khoản" and scope.unit == "gói"
    answer = period_answer(figures(measures=["revenue", "quantity_sold"]), scope, TODAY)[0]
    assert "Tổng quan" not in answer and "**2.048 gói**" in answer


def test_a_word_that_means_several_products_lists_them():
    scope = scope_of({"product": PRODUCTS[1:]}, {"product": "sữa"}, None, PRODUCTS)
    assert scope.phrase == ' của 2 mặt hàng khớp "sữa"' and scope.unit == "sản phẩm"
    assert scope.caveats == ('"sữa" khớp 2 mặt hàng: Sữa chua, Sữa tắm.',)


# --------------------------------------------------------------------------- a split

def test_a_ranking_names_the_first_and_counts_the_rest():
    rows = [sold(n * 100, n * 108, 1, n, f"Nhóm {n}") for n in range(1, 13)]
    answer, caveats = period_answer(figures(by="category", groups=rows), Scope(), TODAY)
    assert answer.startswith("Nhóm hàng có doanh thu cao nhất tháng 11/2026 là **Nhóm 12**: 1.200 đồng.")
    assert "| Nhóm 12 | 1.200 | 15,4% |" in answer and "| Nhóm 3 |" in answer and "| Nhóm 2 |" not in answer
    assert caveats[0] == "Bảng hiện 10 trong 12 nhóm hàng."
    assert answer.endswith("Doanh thu tháng 11/2026 là **111.674.550 đồng** chưa VAT (120.738.885 đồng gồm VAT, là số "
                           "trên trang Tổng quan).")


def test_the_unit_of_each_product_and_a_tie_at_the_top():
    rows = [sold(key=10, label="Mì Hảo Hảo", quantity="24.000"), sold(key=11, label="Sữa chua", quantity="24.000"),
            sold(key=12, label="Sữa tắm", quantity="1.500")]
    scope = scope_of({}, {}, None, PRODUCTS)
    answer = period_answer(figures(measures=["quantity_sold"], by="product", groups=rows, limit=1), scope, TODAY)[0]
    assert answer.startswith("Có **2 mặt hàng** cùng có số lượng bán cao nhất tháng 11/2026: 24.")
    assert "| Mì Hảo Hảo | 24 gói |" in answer and "| Sữa tắm | 1,5 chai |" in answer


def test_the_slowest_products_are_those_nobody_bought():
    rows = [sold(key=10, label="Mì Hảo Hảo", quantity="24.000")]
    unsold = [{**EMPTY, "key": 11, "label": "Sữa chua"}, {**EMPTY, "key": 12, "label": "Sữa tắm"}]
    scope = scope_of({}, {}, None, PRODUCTS)
    facts = {"measures": ["quantity_sold"], "by": "product", "groups": rows, "unsold": unsold, "limit": 1}
    answer = period_answer(figures(order="lowest", **facts), scope, TODAY)[0]
    assert answer.startswith("Có **2 mặt hàng** không bán được trong tháng 11/2026.")
    assert "| Sữa tắm | 0 chai |" in answer
    best = period_answer(figures(order="highest", **facts), scope, TODAY)[0]
    assert "là **Mì Hảo Hảo**: 24 gói" in best and "Sữa tắm" not in best


def test_rows_of_two_periods_are_matched_even_when_one_is_missing():
    october, september = month(10), month(9)
    now = [sold(500, 540, 1, 1, "Bánh kẹo"), sold(100, 108, 1, 2, "Đồ uống")]
    before = [sold(300, 324, 1, 2, "Đồ uống"), sold(50, 54, 1, 3, "Gia vị")]
    c = compared("named", october, LAST[10], september, LAST[9], sold(600, 648, 2), sold(350, 378, 2), now, before)

    def says(order):
        return period_answer(figures(october, sold(600, 648, 2), last_day=LAST[10], by="category", groups=now,
                                     comparisons=[c], order=order, limit=1), Scope(), TODAY)[0]

    assert says("rise").startswith("Nhóm hàng tăng nhiều nhất về doanh thu là **Bánh kẹo**: **tăng 500 đồng**.")
    fall = says("fall")
    assert fall.startswith("Nhóm hàng giảm nhiều nhất về doanh thu là **Đồ uống**: **giảm 200 đồng (66,7%)**.")
    assert "| Nhóm hàng | tháng 10/2026 | tháng 9/2026 | Chênh lệch |" in fall
    assert "| Đồ uống | 100 | 300 | −200 |" in fall and "| Gia vị | 0 | 50 | −50 |" in fall


def test_nothing_rose():
    october, september = month(10), month(9)
    row = [sold(100, 108, 1, 2, "Đồ uống")]
    c = compared("named", october, LAST[10], september, LAST[9], row[0], row[0], row, row)
    answer = period_answer(figures(october, row[0], last_day=LAST[10], by="category", groups=row, comparisons=[c],
                                   order="rise", limit=1), Scope(), TODAY)[0]
    assert answer.startswith("Không có nhóm hàng nào tăng so với tháng 9/2026.")


def test_days_come_in_order_with_the_ones_nobody_bought_on():
    rows = [sold(10, 11, 1, date(2026, 11, 12)), sold(30, 33, 1, date(2026, 11, 14))]
    answer = period_answer(figures(by="day", groups=rows), Scope(), TODAY)[0]
    assert "cao nhất là **14/11/2026** (30 đồng), thấp nhất là **01/11/2026** (0 đồng)" in answer
    assert "| 12/11/2026 | 10 |\n| 13/11/2026 | 0 |\n| 14/11/2026 | 30 |" in answer
    assert "| 15/11/2026 |" not in answer  # the data stops there


def test_a_week_cut_by_the_period_is_named_by_the_days_counted():
    rows = [sold(10, 11, 1, date(2026, 10, 26)), sold(30, 33, 1, date(2026, 11, 2))]
    answer = period_answer(figures(by="week", groups=rows), Scope(), TODAY)[0]
    assert "| 01/11/2026 | 10 |" in answer and "| 02–08/11/2026 | 30 |" in answer


def test_a_long_period_is_split_into_longer_steps():
    year, quarter = resolve(Period(unit="year", back=0), TODAY), resolve(Period(unit="quarter", quarter=3), TODAY)
    assert split_by("day", month(10)) == ("day", None) and split_by("none", year) == ("none", None)
    assert split_by("day", quarter) == ("week", "Kỳ này dài nên em chia theo tuần thay vì ngày.")
    assert split_by("day", year)[0] == split_by("week", year)[0] == "month"


# --------------------------------------------------------------------------- stock and debts

def held(key, label, quantity, value=0, minimum=0, unit="hộp", items=1):
    return {"key": key, "label": label, "quantity": Decimal(quantity), "value": Decimal(value),
            "minimum": Decimal(minimum), "unit": unit, "items": items}


def test_stock_of_one_product():
    one = [held(1, "Sữa chua", 12, minimum=20)]
    scope = scope_of({"product": PRODUCTS[1:2]}, {"product": "sữa chua"}, None, PRODUCTS)
    assert stock_answer(["stock_quantity"], one, "product", scope, ranking=False)[0] == (
        "Hiện còn **12 hộp** Sữa chua. Số này không quá mức tối thiểu đã đặt (20).")
    assert stock_answer(["stock_quantity"], [held(1, "Sữa chua", 0)], "product", scope, ranking=False)[0] == (
        "Hiện **hết hàng** Sữa chua.")


def test_stock_of_a_product_with_two_variants_gives_the_sum_first():
    rows = [held(1, "Sữa chua (Lốc)", 5), held(2, "Sữa chua (Hộp)", 7)]
    scope = scope_of({"product": PRODUCTS[1:2], "warehouse": [{"id": 1, "name": "Quận 1"}]},
                     {"product": "sữa chua", "warehouse": "quận 1"}, None, PRODUCTS)
    answer = stock_answer(["stock_quantity"], rows, "product", scope, ranking=False)[0]
    assert answer.startswith("Hiện còn **12 hộp** Sữa chua tại Quận 1.\n\n| Mặt hàng | Còn trong kho |")


def test_stock_of_the_whole_shop_and_its_value():
    total = [held(0, None, 207715, 7950287000, items=209)]
    answer = stock_answer(["stock_quantity", "stock_value"], total, "none", Scope())[0]
    assert answer == ("Hiện còn **207.715 sản phẩm**, của 209 mặt hàng tính theo quy cách. Giá trị tồn kho hiện tại là "
                      "**7.950.287.000 đồng** theo giá vốn, là số trên trang Tổng quan.")
    ranked = stock_answer(["stock_value"], [held(1, "A", 1, 10), held(2, "B", 9, 5)], "product", Scope(), limit=1)[0]
    assert ranked.startswith("Mặt hàng tồn nhiều nhất là **A**: 10 đồng.")


def test_products_running_out():
    answer, _ = low_stock_answer([held(1, "Giấy A4", 0, minimum=30, unit="ram"), held(2, "Bút", 4, minimum=5)], Scope())
    assert answer.startswith("Có **2 mặt hàng** sắp hết (tồn không quá mức tối thiểu đã đặt), trong đó 1 mặt hàng đã "
                             "hết.")
    assert "| Giấy A4 | 0 ram | 30 |" in answer
    assert low_stock_answer([], Scope(" của nhóm Đồ uống"))[0] == (
        "Hiện không có mặt hàng nào sắp hết của nhóm Đồ uống: tồn đều trên mức tối thiểu đã đặt.")


def owed(key, label, debt, overdue=0, opening=0, orders=1):
    return {"key": key, "label": label, "debt": Decimal(debt), "overdue": Decimal(overdue), "opening": Decimal(opening),
            "orders": orders, "overdue_orders": int(overdue > 0)}


def test_debts_to_suppliers():
    rows = [owed(1, "An Phát", 13, 8, 5), owed(2, "Minh Long", 20)]
    assert debt_answer(rows, "none", Scope(), False)[0] == (
        "Đang nợ nhà cung cấp **33 đồng**, trong đó 8 đồng đã quá hạn. Số này gồm 2 phiếu nhập chưa trả hết và 5 đồng "
        "nợ đầu kỳ.")
    listed = debt_answer(rows, "supplier", Scope(), False)[0]
    assert listed.startswith("Nhà cung cấp đang nợ nhiều nhất là **Minh Long**: 20 đồng.")
    late = debt_answer(rows, "supplier", Scope(), True)[0]
    assert "Nhà cung cấp đang nợ quá hạn nhiều nhất là **An Phát**: 8 đồng." in late and "| Minh Long |" not in late
    assert debt_answer([owed(1, "An Phát", 5, opening=5, orders=0)], "none", Scope(" từ An Phát"), False)[0] == (
        "Đang nợ An Phát **5 đồng**, trong đó 0 đồng đã quá hạn. Số này là nợ đầu kỳ 5 đồng.")
    assert debt_answer([], "none", Scope(), False)[0] == "Hiện không còn nợ nhà cung cấp nào."
    assert debt_answer([owed(2, "Minh Long", 20)], "none", Scope(), True)[0].startswith(
        "Hiện không có khoản nợ nhà cung cấp nào quá hạn.")


# --------------------------------------------------------------------------- what cannot be answered

def test_what_is_missing_comes_with_something_to_ask_instead():
    assert cannot(CANNOT["customers"], "Doanh thu tháng 11/2026").endswith(
        'Câu gần nhất em trả lời được: "Doanh thu tháng 11/2026".')
    assert "Em xem được doanh thu, lãi gộp" in cannot(CANNOT["bank"])
    assert not_found("product", "sữa Mlo", ["Sữa Milo", "Sữa Fami"]) == (
        'Em không tìm thấy mặt hàng nào tên "sữa Mlo" trên hệ thống. Có phải anh/chị hỏi Sữa Milo hoặc Sữa Fami?')
