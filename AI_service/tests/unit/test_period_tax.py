"""VAT and PIT of a period from the ERP in the chat workflow (spec 2026-11-16 §7)."""

from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.config import Settings
from app.modules.calculators.application.service import PeriodTaxCalculator
from app.modules.calculators.domain.period_bases import BASES
from app.modules.tax_qa.domain.period_tax import (
    amount_asked,
    period_block,
    period_clarification,
    period_known,
    period_requested,
    period_statements,
    span_asked,
    taxes_asked,
)
from app.modules.tax_qa.workflows.nodes.period_tax import make_nodes

TODAY = date(2026, 11, 16)
SCREENSHOT = ("bạn thử tính thuế GTGT, TNCN và TNDN mà doanh nghiệp siêu thị này của tôi phải đóng trong quý 3 "
              "(tháng 7, tháng 8, tháng 9) giúp tôi xem")
FIGURES = {"vat_method": "DEDUCTION", "months": {
    "2026-08": {"sales_vat": "20470109.00", "return_vat": "24890.00", "sale_count": 369, "return_count": 7,
                "purchase_vat": "181168230.00", "purchase_count": 103, "no_invoice_vat": "0", "no_invoice_count": 0,
                "cash_large_vat": "0", "cash_large_count": 0, "unpaid_large_vat": "120506820.00",
                "unpaid_large_count": 68, "cogs": "188554000.00",
                "payroll": {"final": {"employees": 36, "total_income": "628247123.00", "taxable_income": "1",
                                      "pit_amount": "6038926.00"}}},
    "2026-09": {"sales_vat": "19811800.50", "return_vat": "24550.00", "sale_count": 357, "return_count": 7,
                "purchase_vat": "144154620.00", "purchase_count": 85, "no_invoice_vat": "0", "no_invoice_count": 0,
                "cash_large_vat": "0", "cash_large_count": 0, "unpaid_large_vat": "95636080.00",
                "unpaid_large_count": 55, "cogs": "182390000.00",
                "payroll": {"final": {"employees": 36, "total_income": "638451449.00", "taxable_income": "1",
                                      "pit_amount": "6038927.00"}}}}}


def state(question=SCREENSHOT, roles=("OWNER",), **extra):
    return {"question": question, "on_date": TODAY, "user_roles": list(roles), "context_chunks": [], **extra}


# --------------------------------------------------------------------------- what the question asks

def test_the_screenshot_asks_vat_and_pit_of_the_third_quarter():
    assert taxes_asked([SCREENSHOT]) == {"VAT", "PIT", "CIT"} and amount_asked([SCREENSHOT])
    assert period_requested(state()) == ({"VAT", "PIT"}, (2026, (7, 9)))


def test_unaccented_and_other_periods_are_read():
    assert period_requested(state("tinh thue gtgt quy 3 phai nop bao nhieu")) == ({"VAT"}, (2026, (7, 9)))
    assert span_asked(["TNCN tháng 9 công ty nộp bao nhiêu"], TODAY) == (2026, (9, 9))
    assert span_asked(["thuế GTGT năm 2025 phải nộp bao nhiêu"], TODAY) == (2025, (1, 12))
    assert span_asked(["thuế GTGT năm ngoái"], TODAY) == (2025, (1, 12))


def test_a_question_without_amount_period_or_vat_pit_is_not_a_period_calculation():
    assert period_requested(state("Thuế GTGT của nước suối là bao nhiêu phần trăm?")) is None  # no period
    assert period_requested(state("Kỳ khai thuế GTGT theo quý áp dụng khi nào?")) is None  # no amount asked
    assert period_requested(state("Tính thuế TNDN quý 3 giúp tôi")) is None  # CIT: cit_calculate's
    deadline = "Siêu thị khai thuế GTGT theo quý thì phải nộp tờ khai quý 3 chậm nhất ngày nào?"
    assert period_requested(state(deadline)) is None  # a deadline, not an amount (live 16/11)
    assert amount_asked(["Thuế GTGT quý 3 phải nộp là bao nhiêu"]) and amount_asked(["số thuế phải đóng quý 3"])


def test_figures_the_user_gives_are_computed_from_not_replaced_by_the_company_total():
    one_person = "Chị kế toán lương 32 triệu đồng, tháng 9/2026 khấu trừ thuế TNCN bao nhiêu?"
    assert period_requested(state(one_person)) is None
    assert period_requested(state("Lương 32tr thì tháng 9 nộp thuế TNCN bao nhiêu")) is None  # shorthand
    assert period_requested(state("Doanh thu tháng 9 là 900 triệu đồng thì phải nộp bao nhiêu thuế GTGT?")) is None
    follow_up = state("Thế nếu có thêm con nhỏ thì sao?", request_units=[{"query": one_person}])
    assert period_requested(follow_up) is None
    # the company's own total, with or without the figure the period answer asked for
    assert period_requested(state("Tháng 9/2026 công ty phải nộp bao nhiêu thuế TNCN?")) == ({"PIT"}, (2026, (9, 9)))
    added = "Thuế GTGT tháng 9 phải nộp bao nhiêu nếu thuế đầu vào khác là 20 triệu đồng?"
    facts = [{"fact_id": "f1", "field": "vat_input_other", "quote": "thuế đầu vào khác là 20 triệu đồng"}]
    assert period_requested(state(added, conversation_resolution={"active_facts": facts}))


# --------------------------------------------------------------------------- the node

class Passage(SimpleNamespace):
    pass


def passages(targets, on_date):
    return [Passage(document_number=d, structure_path=p, token_count=200, chunk_id=f"{d}|{p}", parent_chunk_id=None,
                    content=next(b.source_quote for b in BASES.values()
                                 if (b.document_number, b.structure_path) == (d, p)),
                    effective_from=date(2026, 1, 1), effective_to=None, document_type="law",
                    document_id="doc", document_title="t", level="khoan", version_id="v", score=1.0,
                    source_type="legal", tax_types=["VAT"], relations=[], context_role="pinned",
                    amends_document_number=None)
            for d, p in targets]


def deps(enabled=True, reader=None):
    reader = reader or SimpleNamespace(
        period_figures=AsyncMock(return_value=FIGURES),
        annual_revenue=AsyncMock(return_value={"amount": Decimal(0), "sale_count": 0, "return_count": 0,
                                               "first_at": None, "last_at": None}))
    settings = Settings(_env_file=None, tax_qa_period_tax_enabled=enabled)
    return SimpleNamespace(settings=settings, period_reader=reader, period_calculator=PeriodTaxCalculator(),
                           retrieval=SimpleNamespace(passages_by_path=AsyncMock(side_effect=passages))), reader


async def run(d, s):
    return await make_nodes(d, None)["period_tax_calculate"](s)


async def test_an_owner_gets_vat_and_pit_computed_with_their_passages_pinned():
    d, reader = deps()
    out = await run(d, state())
    view = out["period_tax"]
    reader.period_figures.assert_awaited_once_with(2026, 7, 9)
    assert view["taxes"]["VAT"]["amount"] == "0 đồng" and view["taxes"]["VAT"]["carry_forward"]
    assert view["taxes"]["PIT"]["amount"] == "12.077.853 đồng"
    assert set(view["labels"]) >= {"vat.formula", "vat.non_cash", "pit.salary_quarterly", "filing.deadline"}
    assert len(out["context_chunks"]) == len(set(view["labels"].values()))


async def test_a_sales_role_is_told_it_may_not_see_the_figures_and_nothing_is_read():
    d, reader = deps()
    out = await run(d, state(roles=["SALES_STAFF"]))
    reader.period_figures.assert_not_awaited()
    assert out["response"]["status"] == "needs_clarification" and "không có quyền" in out["response"]["answer"]
    assert "thuế GTGT đầu vào được khấu trừ" in out["response"]["clarification"]
    assert "chi phí được trừ" in out["response"]["clarification"]  # CIT was asked too


async def test_an_erp_failure_or_the_flag_off_leaves_the_turn_alone():
    failing = SimpleNamespace(period_figures=AsyncMock(side_effect=OSError("down")), annual_revenue=AsyncMock())
    assert await run(deps(reader=failing)[0], state()) == {}
    assert await run(deps(enabled=False)[0], state()) == {}
    assert await run(deps()[0], state("Thuế suất GTGT của gạo là bao nhiêu?")) == {}


async def test_a_full_prior_year_decides_quarterly_filing():
    row = {"amount": Decimal(60 * 10 ** 9), "sale_count": 9000, "return_count": 1,
           "first_at": datetime(2025, 1, 2), "last_at": datetime(2025, 12, 30)}
    reader = SimpleNamespace(period_figures=AsyncMock(return_value=FIGURES), annual_revenue=AsyncMock(return_value=row))
    view = (await run(deps(reader=reader)[0], state("thuế GTGT quý 3 phải nộp bao nhiêu")))["period_tax"]
    assert view["taxes"]["VAT"]["filing"]["quarterly"] is False and "PIT" not in view["taxes"]


# --------------------------------------------------------------------------- what the agent sees and code adds

async def computed_view():
    return (await run(deps()[0], state()))["period_tax"]


async def test_the_block_shows_every_step_with_its_label_and_the_known_figures_cover_them():
    view = await computed_view()
    block = period_block(view)
    assert "THUẾ GTGT" in block and "THUẾ TNCN" in block and f"[{view['labels']['vat.formula']}]" in block
    assert "không phải thuế của chính doanh nghiệp" in block and "Chỉ có số liệu tháng 8, 9/2026" in block
    assert "KHÔNG lặp lại" in block  # summary, assumptions and figures to add are shown by code
    known = period_known(view)
    assert "12.077.853 đồng" in known and "31/10/2026" in known


async def test_code_states_an_amount_the_answer_left_out_citing_the_step_passage():
    view = await computed_view()
    chunks = [{"label": label, "quotes": [BASES[key].source_quote]} for key, label in view["labels"].items()]
    added = period_statements(view, [{"text": "Thuế GTGT quý 3/2026 phải nộp 0 đồng [C1]."}], chunks)
    assert len(added) == 1 and "12.077.853 đồng" in added[0]["text"]
    assert added[0]["text"].startswith("Thuế TNCN tháng 8, 9/2026 tạm tính")  # the months with data, not "quý 3"
    assert added[0]["refs"] == [[view["labels"]["pit.salary_quarterly"], 1]]


async def test_the_clarification_lists_what_the_user_may_add_and_nothing_for_a_denial():
    ask = period_clarification(await computed_view())
    assert ask.startswith("Để tính chính xác hơn") and "Thuế TNCN:" in ask
    assert "Thuế GTGT: số thuế GTGT còn được khấu trừ" in ask
    assert period_clarification({"denied": True, "taxes": {}}) is None
    assert period_block({"denied": True}) == ""


async def test_the_assumptions_are_shown_by_code_as_caveats():
    from app.modules.tax_qa.domain.period_tax import period_caveats

    caveats = period_caveats(await computed_view())
    assert any(c.startswith("Thuế GTGT: ") and "phiếu nhập" in c for c in caveats)
    assert not any("không có số liệu của" in c for c in caveats)  # said once, in the summary's first line
    assert period_caveats({"denied": True}) == []
    cit = {"income_derivation": {"cost_erp": {"cogs_basis": "current_cost"}}}
    notes = period_caveats(None, cit)
    assert "giá vốn hiện tại" in notes[0] and "BHXH, BHYT, BHTN" in notes[1]
    assert len(period_caveats(None, {"income_derivation": {"cost_erp": {"cogs_basis": "sale_snapshot"}}})) == 1


def test_data_gaps_leave_the_missing_sources_on_an_erp_turn_law_gaps_stay():
    from app.modules.tax_qa.domain.period_tax import computed_from_erp, without_data_gaps

    missing = ["Không có câu nguồn xác lập rằng các số liệu GTGT lấy từ hệ thống.",
               "Chưa có số liệu tháng 7 và tháng 8/2026 để tính đủ quý 3.",
               "Nguồn không nêu cách tính riêng số TNDN tạm nộp cho quý 3."]
    assert without_data_gaps(missing) == [missing[2]]
    assert computed_from_erp({"taxes": {}}, None) and not computed_from_erp(None, {"income_derivation": {}})
    assert computed_from_erp(None, {"rate_scenarios": [{}]}) and not computed_from_erp({"denied": True}, None)


# --------------------------------------------------------------------------- feedback 16/11


def test_without_prior_year_revenue_the_current_size_decides_monthly_filing():
    from app.modules.calculators.domain.vat import compute_vat

    sept = {**FIGURES["months"]["2026-09"], "sales_revenue": "5569771050", "return_revenue": "0"}
    view = compute_vat({"vat_method": "DEDUCTION", "months": {"2026-09": sept}}, ["2026-07", "2026-08", "2026-09"],
                       None, "quý 3/2026")
    assert view["filing"]["quarterly"] is False and view["filing"]["deadlines"] == [
        {"months": "tháng 9/2026", "deadline": "20/10/2026"}]
    assert any("trên 50 tỷ đồng" in a and "theo tháng" in a for a in view["assumptions"])
    assert view["covered"] == "tháng 9/2026"
    # a zero part is left out of the step ("trừ 0 đồng hóa đơn trả hàng")
    assert "trả hàng" not in compute_vat({"vat_method": "DEDUCTION", "months": {"2026-09": {
        **sept, "return_vat": "0"}}}, ["2026-09"], None, "tháng 9/2026")["steps"][0]["substituted"]


async def test_the_summary_table_comes_first_and_says_which_months_it_covers():
    from app.modules.tax_qa.domain.period_tax import period_summary

    table = period_summary(await computed_view())
    lines = table.splitlines()
    assert lines[0].startswith("**Tạm tính quý 3/2026") and "chỉ có số liệu tháng 8, 9/2026" in lines[0]
    assert lines[2] == "| Loại thuế | Số tạm tính | Hạn nộp |"
    assert any(r.startswith("| Thuế TNCN | 12.077.853 đồng |") for r in lines)
    cit = {"rate_scenarios": [{"rate_text": "15%", "amount": "1 đồng", "low": None, "high": "3000000000"},
                              {"rate_text": "20%", "amount": "2 đồng", "low": "50000000000", "high": None}],
           "run_rate": "66837252600"}
    assert "| Thuế TNDN (tạm tính, thuế suất 20%) | 2 đồng | tạm nộp chậm nhất 31/10/2026 |" in period_summary(
        await computed_view(), cit)


async def test_the_figures_to_add_ask_business_type_and_employer_insurance():
    view = await computed_view()
    cit = {"tax_year": 2026, "income_derivation": {"span": "quý 3/2026", "cost_erp": {"insurance_base": "120000000"}}}
    ask = period_clarification(view, cit, {})
    lines = ask.splitlines()
    assert lines[1].startswith("- Loại hình doanh nghiệp và ngành nghề")
    assert "BHXH, BHYT, BHTN doanh nghiệp đóng quý 3/2026 (lương đóng bảo hiểm trên hệ thống: 120.000.000 đồng)" in ask
    assert "Loại hình" not in period_clarification(view, None, {"business_type": "COMPANY", "industry": "bán lẻ"})


def test_the_rate_matching_the_current_size_is_the_likely_one():
    from app.modules.tax_qa.domain.cit_income import likely_case, scenario_lines, unlikely_cases

    cases = [{"rate_text": "15%", "low": None, "high": "3000000000", "condition": "a", "substituted": "x",
              "amount": "1 đồng"},
             {"rate_text": "20%", "low": "50000000000", "high": None, "condition": "c", "substituted": "y",
              "amount": "2 đồng"}]
    assert likely_case(cases, "66837252600") is cases[1] and likely_case(cases, None) is None
    view = {"tax_year": 2026, "run_rate": "66837252600", "rate_scenarios": cases}
    lines = scenario_lines(view)
    # feedback 16/11 (answer too long): the model writes the likely case only; code notes the others in one line each
    assert len(lines) == 2 and "(phù hợp quy mô hiện tại)" in lines[1] and "20%" in lines[1]
    assert "khó xảy ra" not in "\n".join(lines) and "15%" not in "\n".join(lines)
    assert unlikely_cases(view) == ["Thuế TNDN: nếu a thì thuế suất 15%, số tạm tính 1 đồng (khó xảy ra với quy mô "
                                    "hiện tại)."]
    assert unlikely_cases({**view, "run_rate": None}) == []  # no size: every case is written by the model
    assert len(scenario_lines({**view, "run_rate": None})) == 3


def fact(field, quote, period="", fact_id="F9"):
    return {"fact_id": fact_id, "field": field, "quote": quote, "period": period, "assertion": "reported",
            "source_turn_id": "t2"}


async def test_the_figures_the_user_adds_are_read_back_and_computed_again():
    """feedback 16/11: the "cần bổ sung" block asked for the input VAT of services, the credit carried and the PIT
    outside the payroll, and the answer to it changed nothing."""
    facts = [fact("vat_input_other", "thuế GTGT đầu vào tiền điện, nước, thuê mặt bằng quý 3 là 2 triệu", "quý 3"),
             fact("vat_carried", "số thuế GTGT còn được khấu trừ kỳ trước chuyển sang là 1 triệu", fact_id="F10"),
             fact("pit_other", "thuế TNCN đã khấu trừ ngoài bảng lương 300 nghìn", fact_id="F11")]
    out = await run(deps()[0], state(conversation_resolution={"active_facts": facts}))
    vat, pit = out["period_tax"]["taxes"]["VAT"], out["period_tax"]["taxes"]["PIT"]
    plain = await run(deps()[0], state())
    before = plain["period_tax"]["taxes"]
    assert "2.000.000 đồng (dịch vụ, chi phí khác người dùng nêu)" in vat["steps"][1]["substituted"]
    assert "1.000.000 đồng (kỳ trước chuyển sang, người dùng nêu)" in vat["steps"][2]["substituted"]
    carried = lambda v: int(v["carry_forward"].split()[0].replace(".", ""))  # noqa: E731
    assert carried(vat) == carried(before["VAT"]) + 3_000_000
    assert vat["missing"] == [] and vat["given"] == ["vat_input_other", "vat_carried"]
    assert not any("chuyển từ kỳ trước (coi như bằng 0)" in a for a in vat["assumptions"])
    assert pit["amount"] == "12.377.853 đồng" and pit["missing"] == [] and "300.000 đồng" in pit["user_figures"]
    ask = period_clarification(out["period_tax"], None, {"business_type": "COMPANY", "industry": "bán lẻ"})
    assert ask is None  # nothing left to add


async def test_a_figure_not_understood_or_of_another_period_is_not_used():
    facts = [fact("vat_input_other", "tiền điện 5 triệu"),                          # names no VAT: refused
             fact("pit_other", "thuế TNCN ngoài bảng lương quý 2 là 1 triệu", "quý 2", "F10")]  # another quarter
    out = await run(deps()[0], state(conversation_resolution={"active_facts": facts}))
    vat, pit = out["period_tax"]["taxes"]["VAT"], out["period_tax"]["taxes"]["PIT"]
    assert vat.get("given") == [] and len(vat["missing"]) == 2 and pit["amount"] == "12.077.853 đồng"


def test_the_insurance_the_user_gives_is_a_cost_and_no_longer_asked():
    from app.modules.tax_qa.domain.cit_income import with_insurance
    from app.modules.tax_qa.domain.period_tax import period_caveats

    costs = {"amount": "1000", "cogs": "600", "payroll": "400", "insurance_base": "400", "months_without_data": []}
    given = {"employer_insurance": {"value": "86000000", "fact_id": "F1"}}
    assert with_insurance(costs, {}) is costs
    added = with_insurance(costs, given)
    assert added["amount"] == "86001000" and added["employer_insurance"] == "86000000"
    cit = {"tax_year": 2026, "income_derivation": {"span": "quý 3/2026", "cost_erp": added}}
    assert "BHXH" not in (period_clarification(None, cit, {}) or "")
    assert any("đã gồm BHXH, BHYT, BHTN doanh nghiệp đóng 86.000.000 đồng người dùng nêu" in n
               for n in period_caveats(None, cit))


def test_an_answer_with_the_code_figures_block_keeps_its_request_open_for_the_reply():
    """live 16/11: "Bổ sung: thuế GTGT đầu vào … 25 triệu" after the quarter answer failed: that request was closed,
    so the reply could not continue it. agent_respond marks the block with clarification_field "details"."""
    from app.modules.tax_qa.domain.task_context import open_requests, task_for_turn

    result = {"status": "answered", "clarification": "Để tính chính xác hơn…", "clarification_field": "details"}
    task = task_for_turn("t1", [], {"mode": "new_topic"}, result)
    assert task["pending_field"] == "details" and task["pending_request_turn_ids"] == ["t1"]
    assert [r["turn_id"] for r in open_requests([{"turn_id": "t1", "status": "answered", "task": task}])] == ["t1"]
    closed = task_for_turn("t1", [], {"mode": "new_topic"}, {"status": "answered"})
    assert open_requests([{"turn_id": "t1", "status": "answered", "task": closed}]) == []


def test_a_question_ending_in_an_amount_does_not_hide_the_codes_figures():
    """live 16/11: "… đóng quý 3 là 88 triệu" + the code's "5.569.771.050 đồng …" read as one text was unreadable,
    so every statement of the follow-up was dropped as stating an unknown amount."""
    from app.modules.tax_qa.workflows.agent_answer import given_amounts

    found = given_amounts("BHXH doanh nghiệp đóng quý 3 là 88 triệu", "5.569.771.050 đồng − 4.897.845.153 đồng")
    assert {Decimal(88_000_000), Decimal(5_569_771_050), Decimal(4_897_845_153)} <= found


def test_amounts_per_rate_case_are_called_the_periods_estimate_not_a_yearly_figure():
    """live 16/11: with rate cases and no single rate, the provisional line said "số của cả năm"."""
    from app.modules.tax_qa.domain.cit_calculation import calculation_block

    income = {"span": "quý 3/2026", "annual": False, "income": "1000", "missing": [], "assumed_zero": [],
              "revenue": {"amount": "5000", "source": "user"}, "cost": "4000"}
    case = {"rate_text": "20%", "condition": "c", "substituted": "1000 × 20%", "amount": "200 đồng", "low": None,
            "high": None}
    view = {"status": "missing_inputs", "rate": None, "conditional_rate": None, "provisional_source": "C6",
            "income_derivation": income, "rate_scenarios": [case], "tax_year": 2026, "steps": [],
            "missing": ["revenue"]}
    block = calculation_block(view)
    assert "số tạm tính từ thu nhập tính thuế của kỳ được hỏi" in block and "số của cả năm" not in block
