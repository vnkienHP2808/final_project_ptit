"""The business_data node in the graph (spec 2026-12-08-store-figures-design §2, §6, §7): the shop's own figures are
answered from the ERP by code; every other question runs as before."""

import asyncio
import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.config import Settings
from app.entrypoints.schemas import ChatResponse
from app.modules.tax_qa.application.business_screen import BusinessScreen, load_examples
from app.modules.tax_qa.domain.business_answer import EMPTY, ERP_UNAVAILABLE, PART_UNCLEAR, PERIOD_UNCLEAR
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes import business_data as node
from app.shared.errors import LLMUnavailableError
from app.shared.progress import listening
from app.shared.tracing import TraceContext
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved

QUESTION = "Doanh thu tháng 11 bao nhiêu, tăng hay giảm so với cùng kì"


def read(*measures, **fields):
    return {"kind": "figures", "measures": list(measures), "by": "none", "order": "highest", "compare": "none",
            "overdue": False, **fields}


def in_month(number):
    return {"unit": "month", "month": number}


NOVEMBER = read("revenue", period=in_month(11), compare="last_year")
PRODUCTS = [{"id": 1, "product_id": 10, "category_id": 7, "name": "Sữa tươi TH", "unit": "hộp", "live": True,
             "search": "Sữa tươi TH Hộp SKU-1"},
            {"id": 2, "product_id": 11, "category_id": 8, "name": "Mì Hảo Hảo", "unit": "gói", "live": True,
             "search": "Mì Hảo Hảo Gói SKU-2"}]


class Screen:
    def __init__(self, figures=True, error=None):
        self.figures, self.error, self.asked = figures, error, []

    async def screen(self, question):
        self.asked.append(question)
        if self.error:
            raise self.error
        return {"figures": self.figures}


class Erp:
    """One row per question; `reads` are what was asked for."""

    def __init__(self, error=None, delay=0.0):
        self.reads, self.error, self.delay = [], error, delay

    async def names(self, kind):
        return PRODUCTS if kind == "product" else [{"id": 7, "name": "Sữa"}, {"id": 8, "name": "Thực phẩm khô"}]

    async def data_days(self, source, first, last):
        await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        known = {11: date(2026, 11, 14), 10: date(2026, 10, 31)}
        return {"first": date(2026, 8, 1), "last": known.get(first.month) if first.year == 2026 else None}

    async def sales(self, first, last, by="none", filters=None, payment=None):
        self.reads.append(("sales", first, last, by, filters, payment))
        row = {**EMPTY, "revenue": Decimal("111674550"), "total": Decimal("120738885.25"), "sales": 164} if (
            first.month == 11) else {**EMPTY, "revenue": Decimal("117849125"), "total": Decimal("127465010.25"),
                                     "sales": 169}
        return [row] if by == "none" else [{**row, "key": 10, "label": "Sữa tươi TH", "quantity": Decimal(5)}]

    async def stock(self, by="none", filters=None, low=False):
        self.reads.append(("stock", by, filters, low))
        return [{"key": 1, "label": "Sữa tươi TH", "quantity": Decimal(9), "value": Decimal(90), "items": 1,
                 "minimum": Decimal(2), "unit": "hộp"}]

    async def debts(self, today, filters=None):
        self.reads.append(("debts", today, filters))
        return []

    async def purchases(self, first, last, by="none", filters=None):
        self.reads.append(("purchases", first, last, by, filters))
        return []


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setattr(node, "vn_today", lambda: date(2026, 12, 7))


def setup(reading=NOVEMBER, *, enabled=True, erp=None, screen=None, **settings):
    gateway = base_gateway(business_data=reading)
    retrieval = FakeRetrieval([retrieved("a", 0.8)])
    base = deps(gateway, retrieval)
    erp = erp or Erp()
    settings = base.settings.model_copy(update={"tax_qa_business_data_enabled": enabled, **settings})
    dependency = replace(base, settings=settings, figures_reader=erp, business_screen=screen or Screen())
    return dependency, gateway, retrieval, erp


def ask(question=QUESTION, roles=("OWNER",), **extra):
    return {**request(question), "user_roles": list(roles), **extra}


def tasks(gateway):
    return [c["task"] for c in gateway.calls]


def outcome(trace):
    return json.loads(next(e for e in trace.events if e.node_name == "business_data_answer").output_excerpt)


# --------------------------------------------------------------------------- answered

async def test_the_owner_gets_the_figures_without_the_router_or_a_law_search():
    dependency, gateway, retrieval, _ = setup(tax_qa_conversation_memory_enabled=True)
    result = await run_tax_qa(ask(), dependency, TraceContext())
    parsed = ChatResponse.model_validate({**result, "session_id": "s", "message_id": "m"})
    assert (parsed.intent, parsed.status, parsed.citations, parsed.needs_expert) == ("business_data", "answered", [],
                                                                                    False)
    assert "**111.674.550 đồng** chưa VAT (120.738.885 đồng gồm VAT" in parsed.answer
    assert "Chưa so được với cùng kỳ năm trước (tháng 11/2025)" in parsed.answer
    assert "So với 14 ngày đầu tháng 10/2026 thì **giảm 6.174.575 đồng (5,2%)**" in parsed.answer
    assert parsed.caveats[0].startswith("Hóa đơn cuối cùng của tháng 11/2026 là ngày 14/11/2026.")
    assert tasks(gateway) == ["business_data"] and retrieval.search_calls == []
    # the model is given the question and the table, never a figure
    assert "111.674" not in gateway.calls[0]["user"] + gateway.calls[0]["system"]
    assert "- stock_value: " in gateway.calls[0]["system"]
    saved = result["_conversation_state"]["business_data"]
    assert saved["question"]["period"]["month"] == 11 and saved["label"] == "doanh thu tháng 11/2026"
    assert "111674550" not in str(result["_conversation_state"])
    assert result["_conversation_state"]["requests"][-1]["status"] == "answered"  # the conversation memory is kept too


async def test_a_name_becomes_ids_and_the_answer_says_which():
    dependency, _, _, erp = setup(read("revenue", product="sữa TH", payment="transfer", period=in_month(11)))
    result = await run_tax_qa(ask("Doanh thu chuyển khoản của sữa TH tháng 11?"), dependency)
    assert erp.reads == [("sales", date(2026, 11, 1), date(2026, 11, 30), "none", {"product": [1]}, "TRANSFER")]
    assert "tháng 11/2026 của Sữa tươi TH trả bằng chuyển khoản" in result["answer"]


async def test_a_group_read_as_a_product_is_found_among_the_groups():
    dependency, _, _, erp = setup(read("revenue", product="thực phẩm khô", period=in_month(11)))
    result = await run_tax_qa(ask("Doanh thu thực phẩm khô tháng 11?"), dependency)
    assert erp.reads[0][4] == {"category": [8]} and "của nhóm Thực phẩm khô" in result["answer"]


async def test_a_name_the_shop_does_not_have_is_said_and_no_total_is_given():
    dependency, _, _, erp = setup(read("revenue", product="bia Tiger", period=in_month(11)))
    result = await run_tax_qa(ask("Doanh thu bia Tiger tháng 11?"), dependency)
    assert result["answer"] == 'Em không tìm thấy mặt hàng nào tên "bia Tiger" trên hệ thống.' and erp.reads == []


async def test_the_slowest_products_include_those_without_a_sale():
    dependency, _, _, _ = setup(read("quantity_sold", by="product", order="lowest", limit=1, period=in_month(11)))
    result = await run_tax_qa(ask("Hàng nào bán chậm nhất tháng 11?"), dependency)
    assert "là **Mì Hảo Hảo**: 0 gói" in result["answer"]


async def test_stock_needs_no_period_and_debts_are_of_today():
    dependency, _, _, erp = setup(read("stock_quantity", product="sữa TH"))
    result = await run_tax_qa(ask("Sữa TH còn bao nhiêu hộp?"), dependency)
    assert result["answer"] == "Hiện còn **9 hộp** Sữa tươi TH."
    assert erp.reads == [("stock", "product", {"product": [1]}, False)]
    dependency, _, _, erp = setup(read("supplier_debt"))
    result = await run_tax_qa(ask("Đang nợ nhà cung cấp bao nhiêu?"), dependency)
    assert result["answer"] == "Hiện không còn nợ nhà cung cấp nào." and erp.reads == [("debts", date(2026, 12, 7), {})]


async def test_a_named_comparison_takes_the_nearest_year():
    dependency, _, _, erp = setup({**NOVEMBER, "compare": "named", "compare_period": in_month(10)})
    result = await run_tax_qa(ask("Doanh thu tháng 11 so với tháng 10"), dependency)
    assert "So với 14 ngày đầu tháng 10/2026" in result["answer"]
    november, october = date(2026, 11, 1), date(2026, 10, 1)
    assert {r[1:3] for r in erp.reads} == {(november, date(2026, 11, 14)), (october, date(2026, 10, 14)),
                                           (november, date(2026, 11, 30))}


async def test_a_split_over_the_one_thing_asked_is_not_a_ranking():
    # gpt-6-luna on 08/12: "Doanh thu nhóm đồ uống" read as that group, split by group
    for reading, question in ((read("revenue", by="category", category="thực phẩm khô", period=in_month(11)),
                               "Doanh thu nhóm thực phẩm khô tháng 11 thế nào?"),
                              (read("revenue", by="product", product="sữa TH", period=in_month(11)),
                               "Doanh thu sữa TH tháng 11 thế nào?")):
        dependency, _, _, erp = setup(reading)
        result = await run_tax_qa(ask(question), dependency)
        assert result["answer"].startswith("Doanh thu tháng 11/2026 của ") and "|" not in result["answer"]
        assert {r[3] for r in erp.reads} == {"none"}
        assert "by" not in result["_conversation_state"]["business_data"]["question"]


async def test_one_month_is_not_split_by_month():
    # the fallback model on 08/12: "tháng 10 năm nay so với tháng 10 năm ngoái" split by month
    dependency, _, _, erp = setup(read("revenue", by="month", period=in_month(11)))
    result = await run_tax_qa(ask("Doanh thu tháng 11 năm nay thế nào?"), dependency)
    assert result["answer"].startswith("Doanh thu tháng 11/2026 là") and {r[3] for r in erp.reads} == {"none"}


async def test_half_a_month_is_read_for_its_own_days():
    dependency, _, _, erp = setup(read("revenue", period=in_month(10)))
    result = await run_tax_qa(ask("Nửa đầu tháng 10 bán được bao nhiêu tiền?"), dependency)
    assert erp.reads[0][1:3] == (date(2026, 10, 1), date(2026, 10, 15)) and "01–15/10/2026" in result["answer"]


async def test_a_follow_up_never_turns_one_product_into_the_whole_shop_silently():
    first = read("stock_quantity", product="sữa TH")
    wrong = read("quantity_sold", period=in_month(11))  # gpt-6-luna, one run of two: the product is gone
    for question, expected in (("Tháng 11 bán được bao nhiêu hộp?", {"product": [1]}), ("Tháng 11 bán thế nào?", {})):
        dependency, _, _, erp = setup([first, wrong])
        answered = await run_tax_qa(ask("Trong kho còn mấy hộp sữa TH?"), dependency)
        history = [{"role": "user", "content": "Trong kho còn mấy hộp sữa TH?"},
                   {"role": "assistant", "content": answered["answer"],
                    "conversation_state": answered["_conversation_state"]}]
        result = await run_tax_qa(ask(question, history=history), dependency)
        assert erp.reads[-1][4] == expected
        assert any("cả cửa hàng, không riêng sữa TH" in c for c in result["caveats"]) is not bool(expected)


# --------------------------------------------------------------------------- roles

async def test_a_role_without_the_right_is_refused_and_the_erp_is_not_read():
    dependency, _, retrieval, erp = setup()
    result = await run_tax_qa(ask(roles=["SALES_STAFF"]), dependency)
    assert result["answer"].startswith("Tài khoản của anh/chị không có quyền xem doanh thu")
    assert result["status"] == "answered" and erp.reads == [] and retrieval.search_calls == []


async def test_a_warehouse_worker_sees_the_stock_but_not_its_value():
    dependency, _, _, erp = setup(read("stock_quantity", "stock_value", product="sữa TH"))
    result = await run_tax_qa(ask("Sữa TH còn bao nhiêu, trị giá bao nhiêu?", roles=["WAREHOUSE_STAFF"]), dependency)
    assert "**9 hộp**" in result["answer"] and "90" not in result["answer"]
    assert result["caveats"][0].startswith("Tài khoản của anh/chị không có quyền xem giá trị tồn kho")


async def test_a_sales_role_still_gets_a_law_question_answered():
    dependency, gateway, retrieval, erp = setup({**read(), "kind": "other"})
    question = "Doanh thu từ bao nhiêu thì dùng hóa đơn từ máy tính tiền?"
    result = await run_tax_qa(ask(question, roles=["SALES_STAFF"]), dependency)
    assert result["intent"] == "tax_question" and retrieval.search_calls and erp.reads == []
    assert tasks(gateway)[:2] == ["business_data", "intent"]
    assert "business_data" not in result.get("_conversation_state", {})


# --------------------------------------------------------------------------- outside the table

async def test_a_figure_the_table_does_not_have_is_said_with_the_nearest_one_and_logged():
    dependency, _, retrieval, erp = setup({**read("revenue", period=in_month(11)), "kind": "missing",
                                           "missing": "customers"})
    trace, question = TraceContext(), "Khách hàng nào mua nhiều nhất tháng 11?"
    result = await run_tax_qa(ask(question), dependency, trace)
    assert result["answer"].startswith("Em không xem được dữ liệu khách hàng")
    assert 'Câu gần nhất em trả lời được: "Doanh thu tháng 11/2026".' in result["answer"]
    assert erp.reads == [] and retrieval.search_calls == []
    logged = outcome(trace)
    assert (logged["outcome"], logged["about"], logged["question"]) == ("cannot", "customers", question)


async def test_the_nearest_question_is_one_this_user_may_ask():
    dependency, _, _, _ = setup({**read("revenue", period=in_month(11)), "kind": "missing", "missing": "employees"})
    result = await run_tax_qa(ask("Nhân viên nào bán giỏi nhất tháng 11?", roles=["SALES_STAFF"]), dependency)
    assert "Doanh thu tháng 11/2026" not in result["answer"]


@pytest.mark.parametrize(("question", "reading", "says"), [
    ("Trung bình một đơn của từng mặt hàng tháng 11", read("average_order", by="product", period=in_month(11)),
     "Em chưa xem được tiền trung bình một đơn theo mặt hàng."),
    ("Tồn kho cuối tháng 10 là bao nhiêu?", read("stock_quantity", period=in_month(10)),
     "Em chỉ xem được tồn kho và công nợ hiện tại"),
    ("Tồn kho cuối tháng 10 là bao nhiêu?", {**read("stock_quantity", period=in_month(10)), "kind": "missing",
                                             "missing": "other"}, "Em chỉ xem được tồn kho và công nợ hiện tại"),
    ("Nhân viên nào có doanh số cao nhất tháng 11?", NOVEMBER, "Em không xem được dữ liệu của từng nhân viên"),
])
async def test_a_reading_the_table_cannot_give_is_not_answered_with_something_else(question, reading, says):
    dependency, _, _, erp = setup(reading)
    result = await run_tax_qa(ask(question), dependency)
    assert result["answer"].startswith(says) and erp.reads == []


async def test_one_product_read_as_the_whole_by_a_weak_model_is_not_answered_with_the_total():
    dependency, _, _, erp = setup()  # gemini-2.5-flash-lite on 07/12: the whole revenue for this question
    result = await run_tax_qa(ask("Doanh thu của sữa TH tháng 11 bao nhiêu?"), dependency)
    assert result["answer"] == PART_UNCLEAR and erp.reads == []


@pytest.mark.parametrize("reading", [
    {**NOVEMBER, "period": in_month(9)},  # nobody wrote 9
    {**NOVEMBER, "period": {"unit": "week"}},  # no week is named
    {**NOVEMBER, "compare": "named", "compare_period": None},
])
async def test_an_unreadable_period_is_asked_for_and_leaves_nothing_owed(reading):
    dependency, _, _, erp = setup(reading)
    result = await run_tax_qa(ask(), dependency)
    assert result["answer"] == PERIOD_UNCLEAR and result["status"] == "answered" and erp.reads == []
    assert "business_data" in result["_conversation_state"]  # "tháng 10" may follow


# --------------------------------------------------------------------------- which questions are read

async def test_a_question_the_screen_stops_never_calls_the_reader():
    screen = Screen(figures=False)
    dependency, gateway, _, _ = setup(screen=screen)
    await run_tax_qa(ask("Hàng hóa xuất khẩu cần hồ sơ gì?"), dependency)
    assert screen.asked and "business_data" not in tasks(gateway)


async def test_a_tax_question_or_a_file_never_reaches_the_screen():
    for question, extra in (("Hàng xuất khẩu chịu thuế suất bao nhiêu?", {}),
                            (QUESTION, {"attached_files": [{"label": "F1", "id": "x", "name": "a.pdf", "kind": "text",
                                                            "content": "Doanh thu 5"}]})):
        dependency, gateway, _, _ = setup()
        await run_tax_qa(ask(question, **extra), dependency)
        assert dependency.business_screen.asked == [] and "business_data" not in tasks(gateway)


async def test_a_follow_up_is_read_with_the_question_it_continues():
    dependency, gateway, _, _ = setup([NOVEMBER, {**NOVEMBER, "period": in_month(10), "compare": "none"}])
    first = await run_tax_qa(ask(), dependency)
    history = [{"role": "user", "content": QUESTION},
               {"role": "assistant", "content": first["answer"], "conversation_state": first["_conversation_state"]}]
    dependency.business_screen.figures = False  # a few words alone mean nothing to it
    second = await run_tax_qa(ask("Còn tháng 10?", history=history), dependency)
    assert second["answer"].startswith("Doanh thu tháng 10/2026 là **117.849.125 đồng**")
    sent = gateway.calls[1]["user"]
    assert QUESTION in sent and '"month": 11' in sent and "111.674.550" not in sent


async def test_the_flag_off_or_no_erp_leaves_the_graph_as_it_was():
    for changes in ({"enabled": False}, {"figures_reader": None}, {"business_screen": None}):
        dependency, gateway, _, _ = setup(**{k: v for k, v in changes.items() if k == "enabled"})
        dependency = replace(dependency, **{k: v for k, v in changes.items() if k != "enabled"})
        result = await run_tax_qa(ask(), dependency)
        assert "business_data" not in tasks(gateway) and result["intent"] == "tax_question"


# --------------------------------------------------------------------------- failures

async def test_the_question_goes_on_as_before_when_the_model_or_the_screen_fails():
    def down(_):
        raise LLMUnavailableError("down")

    for options in ({"reading": down}, {"screen": Screen(error=OSError("no model"))}):
        dependency, _, retrieval, _ = setup(**options)
        result = await run_tax_qa(ask(), dependency)
        assert result["intent"] == "tax_question" and retrieval.search_calls


@pytest.mark.parametrize("erp", [Erp(error=OSError("down")), Erp(delay=0.2)])
async def test_an_erp_that_fails_or_is_slow_is_said_and_no_law_is_searched(erp):
    dependency, _, retrieval, _ = setup(erp=erp, tax_qa_business_data_seconds=0.05)
    result = await run_tax_qa(ask(), dependency)
    assert (result["answer"], result["status"], result["error_code"]) == (ERP_UNAVAILABLE, "error", "erp_unavailable")
    assert retrieval.search_calls == []


async def test_a_streamed_turn_says_what_it_reads():
    dependency, _, _, _ = setup()
    events = []
    with listening(lambda *event: events.append(event)):
        await run_tax_qa(ask(), dependency)
    assert any("Xem doanh thu tháng 11/2026 trên hệ thống" in str(e) for e in events)


# --------------------------------------------------------------------------- the screen itself

class Embedder:
    """Two directions: figures and everything else."""

    def __init__(self):
        self.batches = 0

    async def embed_batch(self, texts):
        self.batches += 1
        return [[1.0, 0.0] if t.startswith("số") else [0.0, 1.0] for t in texts]

    async def embed_query(self, text):
        return {"số": [1.0, 0.0], "gần": [0.7, 0.72], "luật": [0.0, 1.0]}[text]


async def test_a_question_passes_when_it_is_about_as_close_to_the_figures():
    embedder = Embedder()
    examples = {"version": "t", "figures": ["số 1"], "other": ["luật"]}
    screen = BusinessScreen(embedder, Settings(_env_file=None), examples)
    assert (await screen.screen("số"))["figures"] and not (await screen.screen("luật"))["figures"]
    close = await screen.screen("gần")
    assert close["figures"] is (close["margin"] >= Settings(_env_file=None).business_screen_min_margin)
    assert embedder.batches == 2  # the examples are embedded once


def test_the_examples_are_not_the_test_questions():
    examples = load_examples()
    cases = json.loads((Path(__file__).parents[1] / "eval" / "business_data.v2.json").read_text("utf-8"))["cases"]
    asked = {c["question"].casefold().strip(" ?") for c in cases}
    assert not asked & {e.casefold().strip(" ?") for label in ("figures", "other") for e in examples[label]}
