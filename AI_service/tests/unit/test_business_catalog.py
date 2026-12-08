"""The declared table of the shop's figures, what is kept of a model's reading and the names a user types
(spec 2026-12-08-store-figures-design §3-4). Pure code, no database and no model."""

import pytest

from app.infrastructure.erp import figures as reader
from app.modules.tax_qa.domain.business_answer import FIGURES
from app.modules.tax_qa.domain.business_catalog import (
    DIMENSIONS,
    MEASURES,
    FiguresQuestion,
    asks_tax,
    catalog_text,
    cleaned,
    left_out,
    match_names,
    near_names,
    unsupported,
    viewable,
)


def asked(*measures, **fields):
    return FiguresQuestion(**{"kind": "figures", "measures": list(measures) or ["revenue"], "by": "none",
                              "order": "highest", "compare": "none", "overdue": False, **fields})


# --------------------------------------------------------------------------- the table

def test_every_declared_split_and_filter_can_be_read():
    splits = {"sales": reader._SALES_BY, "purchases": reader._PURCHASES_BY, "debts": {"supplier"},
              "stock": {"product", "category", "warehouse"}}
    filters = {"sales": {*reader._SALES_FILTERS, "payment"}, "purchases": reader._PURCHASES_FILTERS,
               "debts": {"supplier"}, "stock": {"product", "category", "warehouse"}}
    for name, measure in MEASURES.items():
        assert set(measure.by) <= set(splits[measure.source]) and set(measure.by) <= set(DIMENSIONS), name
        assert set(measure.filters) <= set(filters[measure.source]), name
        assert measure.roles and (measure.source in {"stock", "debts"} or name in FIGURES), name
        assert f"- {name}: " in catalog_text()


def test_each_figure_is_for_the_roles_that_see_it_in_the_software():
    everything = list(MEASURES)
    assert viewable(everything, ["OWNER"]) == everything
    assert viewable(everything, ["WAREHOUSE_STAFF"]) == ["stock_quantity", "low_stock", "purchases"]
    assert "purchases" not in viewable(everything, ["ADMIN"]) and "stock_value" in viewable(everything, ["ADMIN"])
    assert viewable(everything, ["SALES_STAFF", "HR_STAFF"]) == viewable(everything, None) == []


def test_a_split_or_filter_the_table_does_not_have_is_said():
    assert unsupported(asked("revenue", by="product")) is None
    assert unsupported(asked("average_order", by="product")) == ("tiền trung bình một đơn", "theo mặt hàng")
    assert unsupported(asked("revenue", "supplier_debt", by="category")) == ("nợ nhà cung cấp", "theo nhóm hàng")
    assert unsupported(asked("purchases", product="sữa")) == ("tiền nhập hàng", "của riêng một mặt hàng")
    assert unsupported(asked("stock_quantity", payment="cash")) == ("số lượng tồn kho", "theo cách trả tiền")


# --------------------------------------------------------------------------- what is kept of the model's reading

def test_a_name_keeps_only_the_words_the_user_typed():
    read = asked(product="Sữa tươi TH True Milk")
    assert cleaned(read, ["doanh thu sữa TH tháng 11", ""], None).product == "Sữa TH"
    assert cleaned(read, ["Còn tháng 10?", "doanh thu sua th"], None).product == "Sữa TH"
    assert cleaned(read, ["Còn tháng 10?", ""], {"product": "sữa TH"}).product == "Sữa TH"


def test_a_name_nobody_typed_leaves_nothing_to_answer():
    assert cleaned(asked(product="Coca Cola"), ["Doanh thu tháng 11 bao nhiêu?", ""], None) is None


def test_conditions_nobody_wrote_are_dropped():
    read = asked(payment="cash", overdue=True, limit=7)
    kept = cleaned(read, ["Doanh thu tháng 11 bao nhiêu?", ""], None)
    assert (kept.payment, kept.overdue, kept.limit) == (None, False, None)
    said = cleaned(read, ["top 7 khoản quá hạn trả tiền mặt", ""], None)
    assert (said.payment, said.overdue, said.limit) == ("cash", True, 7)
    assert cleaned(asked(limit=1), ["Mặt hàng nào bán chạy nhất?", ""], None).limit == 1
    assert cleaned(asked(limit=500), ["top 500 sản phẩm", ""], None).limit == 20


@pytest.mark.parametrize(("question", "previous", "limit"), [
    ("Ba mặt hàng mang về nhiều tiền nhất tháng 10 là gì?", None, 3),  # gpt-6-luna read it right, code dropped it
    ("nam san pham ban chay nhat", None, 5),
    ("top mười nhà cung cấp nợ nhiều", None, 10),
    ("Còn tháng 9?", {"limit": 5}, 5),  # two questions after "top 5"
    ("Mặt hàng nào bán chạy năm nay?", None, None),
])
def test_how_many_rows_may_be_written_in_words(question, previous, limit):
    read = asked("quantity_sold", by="product", limit=limit or (5 if "năm" in question else 3))
    assert cleaned(read, [question, ""], previous).limit == limit


def test_the_saved_reading_has_only_what_it_says():
    assert asked("quantity_sold", by="product", limit=1, period={"unit": "month", "month": 11}).saved() == {
        "kind": "figures", "measures": ["quantity_sold"], "by": "product", "limit": 1,
        "period": {"unit": "month", "month": 11}}


# --------------------------------------------------------------------------- words the model may miss

@pytest.mark.parametrize("question", [
    "Doanh thu bao nhiêu thì phải nộp thuế GTGT?", "Tháng 11 phải nộp bao nhiêu thuế GTGT?",
    "Doanh thu tháng 11 và thuế GTGT phải nộp?", "sua th chiu thue suat bao nhieu", "Còn TNDN?", "VAT của gạo là mấy %",
])
def test_a_tax_question_is_not_a_figures_one(question):
    assert asks_tax(question)


@pytest.mark.parametrize("question", [
    "Doanh thu tháng 11 chưa VAT là bao nhiêu?", "Doanh thu tháng 11 tính cả thuế GTGT là bao nhiêu?",
    "Tiền thuê mặt bằng tháng này bao nhiêu", "Mặt hàng nào bán chạy nhất?", "doanh thu đã gồm thuế tháng 10",
])
def test_which_revenue_or_a_rent_is_not_a_tax(question):
    assert not asks_tax(question)


@pytest.mark.parametrize("question", [
    "Doanh thu của sữa TH tháng 11 bao nhiêu?", "Doanh thu từ bánh kẹo tháng 10", "Doanh số nhóm đồ uống quý 3",
    "doanh thu chi nhánh 2 tháng 11", "Doanh thu chuyển khoản tháng 11 bao nhiêu", "Lãi của mì Hảo Hảo tháng 10",
])
def test_a_part_of_the_sales_is_seen_in_the_words(question):
    assert left_out(question, asked()) == "part"
    assert left_out(question, asked(product="x")) is None and left_out(question, asked(by="category")) is None


def test_people_are_seen_in_the_words():
    assert left_out("Nhân viên nào có doanh số cao nhất tháng 11?", asked()) == "employees"
    assert left_out("Khách hàng nào mua nhiều nhất?", asked()) == "customers"


@pytest.mark.parametrize("question", [
    "Doanh thu tháng 11 bao nhiêu, tăng hay giảm so với cùng kì", "Doanh thu của cửa hàng tháng 11",
    "Doanh thu cửa hàng mình tháng này", "doanh thu của công ty quý 3", "Doanh thu từ tháng 8 đến tháng 10",
    "Doanh thu từ 1/11 đến 14/11", "Doanh thu từ đầu năm đến nay", "Doanh thu của tháng 10",
    "Doanh thu bên mình hôm nay", "Doanh thu tất cả sản phẩm tháng 11", "Doanh thu của siêu thị tuần này",
    "Tháng 11 bán được bao nhiêu sản phẩm?",
])
def test_the_whole_shop_is_not_a_part(question):
    assert left_out(question, asked()) is None


# --------------------------------------------------------------------------- names

ITEMS = [{"name": n} for n in (
    "Sữa tươi TH True Milk", "Sữa chua Vinamilk", "Sữa chua Vinamilk có đường", "Cà phê hộp", "Mì Hảo Hảo", "Đồ uống",
    "Do uong", "DEMO - Cửa hàng Thủ Đức", "Cong ty TNHH An Phat", "Gạo ST25", "Bìa hồ sơ A4")]


@pytest.mark.parametrize(("typed", "names"), [
    ("sữa TH", ["Sữa tươi TH True Milk"]),
    ("sua th", ["Sữa tươi TH True Milk"]),
    ("sưa th", ["Sữa tươi TH True Milk"]),
    ("mi hao hao", ["Mì Hảo Hảo"]),
    ("cá hộp", []),  # not "Cà phê hộp"
    ("nhóm đồ uống", ["Đồ uống"]),
    ("do uong", ["Đồ uống", "Do uong"]),
    ("cửa hàng thủ đức", ["DEMO - Cửa hàng Thủ Đức"]),
    ("An Phát", ["Cong ty TNHH An Phat"]),  # stored without accents
    ("nhà cung cấp An Phát", ["Cong ty TNHH An Phat"]),
    ("sữa chua vinamilk", ["Sữa chua Vinamilk"]),  # exactly this one, not the longer name
    ("sữa chua", ["Sữa chua Vinamilk", "Sữa chua Vinamilk có đường"]),
    ("gạo st25", ["Gạo ST25"]),
    ("hàng", ["DEMO - Cửa hàng Thủ Đức"]),
    ("bia", ["Bìa hồ sơ A4"]),
    ("bia Tiger", []),
])
def test_names_are_found_by_every_word_typed(typed, names):
    assert [i["name"] for i in match_names(typed, ITEMS)] == names


def test_a_variant_or_sku_is_part_of_what_is_searched():
    items = [{"name": "Coca Cola", "search": "Coca Cola Lon 330ml", "id": 0},
             {"name": "Coca Cola", "search": "Coca Cola Chai 1,5L", "id": 1}]
    assert [i["id"] for i in match_names("coca cola", items)] == [0, 1]
    assert [i["id"] for i in match_names("coca lon", items)] == [0]


def test_where_the_tone_is_written_does_not_matter():
    assert match_names("khoá hoà phát", [{"name": "Khóa Hòa Phát"}])


def test_close_names_are_offered_only_when_most_words_agree():
    assert near_names("sữa chua Vinamlk", ITEMS)[0] == "Sữa chua Vinamilk"
    assert near_names("bia Tiger", ITEMS) == [] and near_names("xe máy", ITEMS) == []
