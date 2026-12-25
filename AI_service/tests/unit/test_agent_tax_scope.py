"""Plan 2026-11-22 item 10: a transaction that touches several taxes. FULL50 008, 030, 036, 037, 042 lacked a whole tax
the corpus holds (008 searched VAT only, never the CIT cost of destroyed goods; 036 searched CIT only, never the PIT of
a uniform given in kind). With the scope step on, code asks once which taxes the transaction touches, searches each by
its own tax code before the first turn, and tells the model to conclude on each."""

from dataclasses import replace

import pytest
from pydantic import ValidationError

from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.domain.legal_terms import law_searches, legal_wording
from app.modules.tax_qa.workflows.agent_answer import AgentAnswer
from app.modules.tax_qa.workflows.agent_tools import ItemLawReview, ItemReview, TaxReview
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.nodes.agent import SCOPE_REVIEWS, item_gaps
from app.shared.errors import LLMError
from app.tax_codes import ALL_CODES, DESCRIPTIONS
from tests.unit.test_agent_answer import (
    ANSWER5,
    V5,
    SearchRetrieval,
    ToolGateway,
    agent_deps,
    agent_state,
    answer,
    call,
    retrieved,
    st,
)

SCOPE = {**V5, "tax_qa_agent_tax_scope": True}
TWO = {"taxes": [{"tax_type": "VAT", "query": "điều chỉnh thuế GTGT đầu vào hàng tiêu hủy"},
                 {"tax_type": "CIT", "query": "chi phí được trừ hàng hóa hư hỏng tiêu hủy"}]}


class TaxedSearch(SearchRetrieval):
    def __init__(self):
        super().__init__()
        self.tax_types = []

    async def hybrid_search(self, query, keywords, **kwargs):
        self.tax_types.append(kwargs.get("tax_types"))
        return await super().hybrid_search(query, keywords, **kwargs)


def fail(user):
    raise LLMError("down")


async def research(gateway, retrieval, state=None, **settings):
    deps = agent_deps(gateway, retrieval, **{**SCOPE, **settings})
    return await make_nodes(deps, None)["agent_research"](state or agent_state(tax_type="VAT"))


async def test_each_tax_the_transaction_touches_is_searched_by_its_own_code_before_the_first_turn():
    retrieval = TaxedSearch()
    gateway = ToolGateway([ANSWER5], answer=[TWO])
    out = await research(gateway, retrieval)
    [scope] = [c for c in gateway.calls if c["schema"] == "TaxScope"]
    assert "Hàng hết hạn tiêu hủy" in scope["user"]
    assert all(DESCRIPTIONS[code] in scope["system"] for code in ("VAT", "CIT", "PIT", "INVOICE"))  # from tax_codes
    assert ["VAT"] in retrieval.tax_types and ["CIT"] in retrieval.tax_types
    first = gateway.turns[0]["messages"][1]["content"]
    assert ("thuế giá trị gia tăng: điều chỉnh thuế GTGT đầu vào hàng tiêu hủy; thuế thu nhập doanh nghiệp: chi phí "
            "được trừ hàng hóa hư hỏng tiêu hủy") in first and "từng ý" in first
    assert "[C2]" in first  # the passages found join the context the first turn reads
    logged = out["agent_searches"][0]
    assert logged["auto"] == "tax_scope" and logged["taxes"] == ["VAT", "CIT"]
    assert [t["args"]["tax_type"] for t in logged["tools"]] == ["VAT", "CIT"]


async def test_one_tax_or_none_adds_no_search_and_no_note():
    for scope in ({"taxes": [{"tax_type": "VAT", "query": "khấu trừ"}]}, {"taxes": []}):
        retrieval = TaxedSearch()
        gateway = ToolGateway([ANSWER5], answer=[scope])
        out = await research(gateway, retrieval)
        assert retrieval.tax_types == [] and "từng ý" not in gateway.turns[0]["messages"][1]["content"]
        assert out["agent_searches"][0] == {"round": 0, "auto": "tax_scope", "taxes": [t["tax_type"] for t in
                                                                                   scope["taxes"]], "tools": []}


async def test_the_scope_is_capped_and_deduplicated():
    many = {"taxes": [{"tax_type": code, "query": f"q {code}"} for code in ("VAT", "VAT", "CIT", "PIT", "INVOICE",
                                                                            "FEE")]}
    retrieval = TaxedSearch()
    out = await research(ToolGateway([ANSWER5], answer=[many]), retrieval)
    assert out["agent_searches"][0]["taxes"] == ["VAT", "CIT", "PIT", "INVOICE"]
    assert len(retrieval.tax_types) == 4


async def test_the_scope_step_never_runs_when_off_and_a_failure_keeps_the_turn():
    retrieval = TaxedSearch()
    gateway = ToolGateway([ANSWER5])
    out = await research(gateway, retrieval, tax_qa_agent_tax_scope=False)
    assert gateway.calls == [] or all(c["schema"] != "TaxScope" for c in gateway.calls)
    assert retrieval.tax_types == [] and not any(s.get("auto") == "tax_scope" for s in out["agent_searches"])

    gateway = ToolGateway([ANSWER5], answer=fail)
    out = await research(gateway, TaxedSearch())
    assert out["agent_searches"][0] == {"round": 0, "auto": "tax_scope", "error": "LLMError"}
    assert out["agent_turns"]  # the answer still comes


async def test_the_scope_prompt_version_is_a_setting():
    gateway = ToolGateway([ANSWER5], answer=[TWO])
    await research(gateway, TaxedSearch(), tax_qa_agent_tax_scope_prompt_version="v1")
    assert any(c["schema"] == "TaxScope" for c in gateway.calls)


async def test_one_tax_may_hold_several_aspects_each_searched():
    """v2: within one tax the aspects that need their own basis (a payment in cash and in kind, registration and
    settlement) are separate items; only an exact repeat is dropped."""
    aspects = {"taxes": [{"tax_type": "PIT", "query": "giảm trừ gia cảnh người làm nhiều nơi"},
                         {"tax_type": "PIT", "query": "quyết toán thuế TNCN người làm nhiều nơi"},
                         {"tax_type": "PIT", "query": "quyết toán thuế TNCN người làm nhiều nơi"}]}
    retrieval = TaxedSearch()
    gateway = ToolGateway([ANSWER5], answer=[aspects])
    out = await research(gateway, retrieval, tax_qa_agent_tax_scope_prompt_version="v2")
    assert retrieval.tax_types == [["PIT"], ["PIT"]]
    assert out["agent_searches"][0]["taxes"] == ["PIT", "PIT"]
    assert "quyết toán thuế TNCN người làm nhiều nơi" in gateway.turns[0]["messages"][1]["content"]


def test_the_checklist_makes_the_model_judge_every_area():
    # 09/12: asked for a list, the model left CIT out of 008 in 3 of 4 runs without having to say so
    areas = [code for code in ALL_CODES if code != "OTHER"]
    wire = response_format_for(TaxReview)["json_schema"]
    assert wire["strict"] and wire["schema"]["$defs"]["AreaVerdicts"]["required"] == areas
    review = {"areas": {code: "yes" if code in ("VAT", "CIT", "INVOICE") else "no" for code in areas},
              "searches": [{"tax_type": code, "query": query} for code, query in (
                  ("CIT", "chi phí được trừ"), ("VAT", " khấu trừ "), ("CIT", "hồ sơ hàng hủy"), ("CIT", "câu thứ ba"),
                  ("INVOICE", " "), ("PIT", "lĩnh vực đã ghi no"))]}
    assert TaxReview.model_validate(review).searches() == [
        ("VAT", "khấu trừ"), ("CIT", "chi phí được trừ"), ("CIT", "hồ sơ hàng hủy")]
    del review["areas"]["PIT"]
    with pytest.raises(ValidationError):
        TaxReview.model_validate(review)


V3 = {"tax_qa_agent_tax_scope_prompt_version": "v3"}


def review(*searches):
    codes = {code for code, _ in searches}
    return {"areas": {code: "yes" if code in codes else "no" for code in ALL_CODES if code != "OTHER"},
            "searches": [{"tax_type": code, "query": query} for code, query in searches]}


class AreaSearches(TaxedSearch):
    """Each tax has its own passages (two of them long), so a test sees which area got room."""

    def __init__(self, tokens=100):
        super().__init__()
        self.tokens, self.ranked = tokens, []

    async def rerank(self, query, candidates, top_k=None):
        self.ranked.append(len(candidates))
        return await super().rerank(query, candidates, top_k)

    async def hybrid_search(self, query, keywords, **kwargs):
        await super().hybrid_search(query, keywords, **kwargs)
        [code] = kwargs["tax_types"]
        return [replace(retrieved(f"{code}{i}", .9, path=f"Điều {code} {i}", content=f"Quy định {code} số {i}."),
                        token_count=self.tokens) for i in (1, 2, 3)]


async def test_v3_gives_every_area_its_own_passages_and_says_which_are_whose():
    retrieval = AreaSearches()
    both = answer(statements=[st("Thuế GTGT: được khấu trừ.", ("C2", 1)), st("TNDN: được trừ.", ("C4", 1))])
    gateway = ToolGateway([both],
                          answer=[review(("VAT", "khấu trừ"), ("CIT", "chi phí được trừ"), ("INVOICE", "hóa đơn"))])
    out = await research(gateway, retrieval, rerank_candidates=6, **V3)
    assert sorted(t[0] for t in retrieval.tax_types) == ["CIT", "INVOICE", "VAT"]
    # one search shares the ranking pool between the areas (five of them side by side timed JEV out on 09/12), but not
    # the five passages of one question: every area keeps its own two, after the context already retrieved (C1)
    assert retrieval.ranked == [2, 2, 2]
    assert [c["chunk_id"] for c in out["agent_chunks"][1:]] == ["VAT1", "VAT2", "CIT1", "CIT2", "INVOICE1", "INVOICE2"]
    assert [c["label"] for c in out["agent_chunks"]] == [f"C{i}" for i in range(1, 8)]
    first = gateway.turns[0]["messages"][1]["content"]
    assert "- thuế thu nhập doanh nghiệp: chi phí được trừ → [C4][C5]" in first
    assert len(gateway.turns) == 1  # both taxes have a conclusion: the answer is not sent back
    assert out["agent_searches"][0]["taxes"] == ["VAT", "CIT", "INVOICE"]


async def test_v3_a_passage_already_in_the_context_takes_no_place_of_an_area():
    # 09/12 run a: 14 of 50 areas added nothing although each had passages above the gate
    held = [{"chunk_id": f"{code}1"} for code in ("VAT", "CIT", "INVOICE", "ACCOUNTING", "TAX_ADMIN")]
    state = agent_state(tax_type="VAT")
    base = state["context_chunks"][0]
    state["context_chunks"] = [{**base, **h, "label": f"C{i}"} for i, h in enumerate(held, 1)]
    scope = review(*((h["chunk_id"][:-1], "q " + h["chunk_id"]) for h in held))
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[scope])
    out = await research(gateway, AreaSearches(), state, **V3)
    assert all(tool["added"] for tool in out["agent_searches"][0]["tools"])


async def test_v3_one_area_leaves_the_turn_as_it_is():
    retrieval = AreaSearches()
    gateway = ToolGateway([ANSWER5], answer=[review(("VAT", "khấu trừ"), ("VAT", "điều chỉnh"))])
    await research(gateway, retrieval, **V3)
    assert retrieval.tax_types == [] and "LĨNH VỰC" not in gateway.turns[0]["messages"][1]["content"]


async def test_v3_searches_every_area_before_the_second_query_of_one():
    wanted = [(code, f"{n} {code}") for code in ("VAT", "CIT", "PIT", "INVOICE") for n in ("một", "hai")]
    retrieval = AreaSearches()
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[review(*wanted)])
    out = await research(gateway, retrieval, **V3)
    asked = [t["args"]["query"] for t in out["agent_searches"][0]["tools"]]
    assert asked == ["một VAT", "một CIT", "một PIT", "một INVOICE", "hai VAT"]


async def test_v3_one_long_area_does_not_take_the_room_of_the_others():
    retrieval = AreaSearches(tokens=1500)
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[review(("VAT", "a"), ("CIT", "b"), ("PIT", "c"))])
    out = await research(gateway, retrieval, **V3)
    assert {"VAT1", "CIT1", "PIT1"} <= {c["chunk_id"] for c in out["agent_chunks"]}


async def test_v3_a_tax_left_without_a_conclusion_is_sent_back_once_and_may_search():
    vat = answer(statements=[st("Thuế GTGT: được khấu trừ.", ("C2", 1))])
    full = answer(statements=[*vat["statements"], st("Chi phí được trừ khi có hồ sơ.", ("C4", 1))])
    two = review(("VAT", "khấu trừ"), ("CIT", "chi phí được trừ"), ("INVOICE", "hóa đơn"))
    gateway = ToolGateway([vat, [call("search_law", query="hồ sơ hàng hủy", tax_type="CIT")], full], answer=[two])
    out = await research(gateway, AreaSearches(), **V3)
    again = gateway.turns[1]["messages"]
    assert again[-2]["role"] == "assistant" and "được khấu trừ" in again[-2]["content"]
    # invoices are not a tax: no conclusion on them is asked for
    assert "thuế thu nhập doanh nghiệp" in again[-1]["content"] and "hóa đơn, chứng từ" not in again[-1]["content"]
    assert len(out["agent_turn"]["statements"]) == 2
    assert [s.get("gaps") for s in out["agent_searches"] if s.get("auto") == "scope_gaps"] == [["CIT"]]

    gateway = ToolGateway([vat, vat], answer=[two])  # still without it: not asked a second time
    assert len((await research(gateway, AreaSearches(), **V3))["agent_turns"]) == 2

    for second in (LLMError("down"), answer(missing=["hồ sơ"])):  # a failure or an empty rewrite keeps the first answer
        gateway = ToolGateway([vat, second], answer=[two])
        assert (await research(gateway, AreaSearches(), **V3))["agent_turn"]["statements"] == vat["statements"]


async def test_v3_a_failed_search_keeps_the_turn():
    gateway = ToolGateway([ANSWER5], answer=[review(("VAT", "a"), ("CIT", "b"))])
    out = await research(gateway, SearchRetrieval(fail=True), **V3)
    assert out["agent_searches"][0]["error"] == "RetrievalError" and out["agent_turn"]["statements"]


V4 = {"tax_qa_agent_tax_scope_prompt_version": "v4"}


def item_review(items, asked, *searches, **steps):
    return {"items": items, **review(*searches), "asked": asked,
            "steps": {"register": "", "withhold": "", "declare": "", "settle": "", **steps}}


def test_v4_keeps_a_search_for_every_item_asked_about_and_one_for_every_other_area():
    # 09/12: v3 judged the taxes right but answered three fees with one rule; v2 split the fees but dropped CIT from 008
    found = ItemReview.model_validate(item_review(
        ["phí A", "phí B", "phí C"], "INVOICE", ("VAT", "khấu trừ"), ("VAT", "câu thừa"), ("CIT", "chi phí được trừ"),
        ("INVOICE", "hóa đơn phí A"), ("INVOICE", "hóa đơn phí B"), ("INVOICE", "hóa đơn phí C"), ("INVOICE", "thứ tư"),
        ("ACCOUNTING", "chứng từ"), ("TAX_ADMIN", "khai thuế")))
    assert found.searches() == [
        ("INVOICE", "hóa đơn phí A"), ("INVOICE", "hóa đơn phí B"), ("INVOICE", "hóa đơn phí C"), ("VAT", "khấu trừ"),
        ("CIT", "chi phí được trừ"), ("TAX_ADMIN", "khai thuế"), ("ACCOUNTING", "chứng từ")]
    wire = response_format_for(ItemReview)["json_schema"]
    assert wire["strict"] and list(wire["schema"]["properties"]) == ["items", "areas", "asked", "searches", "steps"]


async def test_v4_searches_the_items_of_one_area_and_asks_for_a_conclusion_on_each():
    retrieval = AreaSearches()
    each = answer(statements=[st("Phí A: hóa đơn điện tử.", ("C2", 1)), st("Phí  b: chứng từ ngân hàng.", ("C4", 1))])
    gateway = ToolGateway([each], answer=[item_review(["phí A", "phí B"], "INVOICE", ("INVOICE", "hóa đơn phí A"),
                                                      ("INVOICE", "hóa đơn phí B"))])
    out = await research(gateway, retrieval, **V4)
    assert retrieval.tax_types == [["INVOICE"], ["INVOICE"]]
    first = gateway.turns[0]["messages"][1]["content"]
    assert "phí A; phí B" in first and "từng khoản" in first and "mở đầu bằng đúng tên khoản" in first
    assert out["agent_searches"][0]["items"] == ["phí A", "phí B"]
    assert len(gateway.turns) == 1  # each item has a statement of its own: the answer is not sent back


async def test_v4_items_answered_together_are_sent_back_once_with_the_taxes_left_out():
    # 030 (09/12, v4): three fees split right, the answer still said "đối với cả ba khoản phí"
    fees = item_review(["phí giao hàng", "phí thẻ"], "INVOICE", ("INVOICE", "hóa đơn phí giao hàng"),
                       ("INVOICE", "hóa đơn phí thẻ"), ("CIT", "chi phí được trừ"))
    merged = answer(statements=[st("Phí giao hàng và phí thẻ cần hóa đơn.", ("C2", 1)),
                                st("Phí giao hàng chuyển khoản.", ("C3", 1)), st("Phí thẻ: không ghi nguồn.")])
    split = answer(statements=[st("Phí giao hàng: hóa đơn.", ("C2", 1)), st("Phí thẻ: chứng từ ngân hàng.", ("C4", 1)),
                               st("Chi phí được trừ khi có hồ sơ.", ("C6", 1))])
    gateway = ToolGateway([merged, split], answer=[fees])
    out = await research(gateway, AreaSearches(), **V4)
    again = gateway.turns[1]["messages"][-1]["content"]
    # a statement naming both does not count, nor one without a source: only the card fee is asked for
    assert "chưa có ý riêng cho: phí thẻ." in again and "thuế thu nhập doanh nghiệp" in again
    assert [(s["gaps"], s["items"]) for s in out["agent_searches"] if s.get("auto") == "scope_gaps"] == [
        (["CIT"], ["phí thẻ"])]
    assert len(out["agent_turn"]["statements"]) == 3

    gateway = ToolGateway([merged, merged], answer=[fees])  # still together: not asked a second time
    assert len((await research(gateway, AreaSearches(), **V4))["agent_turns"]) == 2


def test_an_item_inside_the_name_of_another_still_needs_a_statement_of_its_own():
    turn = AgentAnswer.model_validate(answer(statements=[st("Phí giao hàng: hóa đơn.", ("C2", 1))])).as_turn()
    assert item_gaps(turn, ["phí", "phí giao hàng"]) == ["phí"]
    turn = AgentAnswer.model_validate(answer(statements=[st("Phí giao hàng: hóa đơn.", ("C2", 1)),
                                                         st("Phí: quy định chung.", ("C3", 1))])).as_turn()
    assert item_gaps(turn, ["phí", "phí giao hàng"]) == []


async def test_v4_searches_the_steps_the_facts_change_before_the_areas_that_are_not_taxes():
    # 037: told in the prompt to think of settlement (v2) the model never did; a required field per step, 4 of 4 (09/12)
    found = item_review(["giảm trừ"], "PIT", ("PIT", "giảm trừ nhiều nơi"), ("CIT", "chi phí lương"),
                        ("TAX_ADMIN", "hồ sơ"), withhold="khấu trừ nhiều nơi", settle="ủy quyền quyết toán",
                        register=" ", declare="giảm trừ nhiều nơi")
    assert ItemReview.model_validate(found).searches() == [
        ("PIT", "giảm trừ nhiều nơi"), ("CIT", "chi phí lương"), ("PIT", "khấu trừ nhiều nơi"),
        ("PIT", "ủy quyền quyết toán"), ("TAX_ADMIN", "hồ sơ")]
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[found])
    out = await research(gateway, AreaSearches(), **V4)
    first = gateway.turns[0]["messages"][1]["content"]
    assert "khấu trừ tại nguồn; quyết toán" in first
    assert out["agent_searches"][0]["steps"] == ["withhold", "settle"]


async def test_v4_a_passage_another_search_already_added_leaves_the_place_to_the_next_one():
    # 030 run a (09/12): the searches of three fees all added the same two passages
    class Same(AreaSearches):
        async def hybrid_search(self, query, keywords, **kwargs):
            rows = await super().hybrid_search(query, keywords, **kwargs)
            return [*rows, replace(rows[0], chunk_id="INVOICE4", structure_path="Điều INVOICE 4")]
    fees = item_review(["phí A", "phí B"], "INVOICE", ("INVOICE", "hóa đơn phí A"), ("INVOICE", "hóa đơn phí B"))
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[fees])
    out = await research(gateway, Same(), **V4)
    assert [c["chunk_id"] for c in out["agent_chunks"][1:]] == ["INVOICE1", "INVOICE2", "INVOICE3", "INVOICE4"]
    one, two = out["agent_searches"][0]["tools"]
    assert (one["added"], one["shared"]) == (["C2", "C3"], [])
    assert (two["added"], two["shared"]) == (["C4", "C5"], ["C2", "C3"])


async def test_v4_one_area_whose_steps_change_is_searched_too():
    retrieval = AreaSearches()
    only = item_review(["giảm trừ"], "PIT", ("PIT", "giảm trừ"), settle="ủy quyền quyết toán")
    await research(ToolGateway([ANSWER5, ANSWER5], answer=[only]), retrieval, **V4)
    assert retrieval.tax_types == [["PIT"], ["PIT"]]


async def test_v4_one_item_is_answered_without_the_note_on_items():
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[item_review(["hàng hủy"], "VAT", ("VAT", "khấu trừ"),
                                                                  ("CIT", "chi phí được trừ"))])
    await research(gateway, AreaSearches(), **V4)
    first = gateway.turns[0]["messages"][1]["content"]
    assert "chi phí được trừ" in first and "từng khoản" not in first


async def test_v4_never_runs_more_searches_than_the_limit_and_keeps_the_items_first():
    retrieval = AreaSearches()
    everything = item_review(["a", "b", "c"], "VAT", ("VAT", "a"), ("VAT", "b"), ("VAT", "c"), ("CIT", "d"),
                             ("PIT", "e"), ("INVOICE", "f"), ("ACCOUNTING", "g"))
    # the law words off: the question ("Hàng hết hạn tiêu hủy") would give item a a search of its own words
    out = await research(ToolGateway([ANSWER5, ANSWER5], answer=[everything]), retrieval,
                         tax_qa_agent_tax_scope_law_words=False, **V4)
    assert [t["args"]["query"] for t in out["agent_searches"][0]["tools"]] == ["a", "b", "c", "d", "e", "f"]


def test_an_item_in_everyday_words_gets_a_search_in_the_law_words_alone():
    # 09/12: "phí thanh toán thẻ" left the bank-fee passage out of 30 candidates; "hóa đơn dịch vụ ngân hàng, ..." 2nd
    assert legal_wording("Phí quẹt thẻ cho ngân hàng") == ["dịch vụ ngân hàng, dịch vụ trung gian thanh toán"]
    assert legal_wording("Thuế giá trị gia tăng đầu vào") == []
    fees = law_searches("Phí giao hàng và phí thanh toán thẻ cần hóa đơn?", ["Phí giao hàng", "Phí thanh toán thẻ"],
                        "hóa đơn")
    assert fees == ["hóa đơn dịch vụ vận chuyển, chuyển phát hàng hóa",
                    "hóa đơn dịch vụ ngân hàng, dịch vụ trung gian thanh toán"]
    # no item in everyday words (042): the words of the question go to the first item, once
    platform = law_searches("Sàn bán hàng nước ngoài thu phí hoa hồng.", ["phí hoa hồng", "thuế bị trừ"], "hóa đơn")
    assert platform[0].startswith("hóa đơn nhà cung cấp ở nước ngoài") and platform[1] is None
    # one item has words of its own: the other keeps the search the model wrote (never words about another thing)
    assert law_searches("Phí thẻ của sàn nước ngoài", ["phí thẻ", "phí A"], "hóa đơn")[1] is None


async def test_v4_searches_an_item_in_the_law_words_without_the_question_and_keeps_what_the_model_wrote():
    retrieval = AreaSearches()
    fees = item_review(["phí giao hàng", "phí A"], "INVOICE", ("INVOICE", "hóa đơn phí giao hàng"),
                       ("INVOICE", "hóa đơn phí A"), ("CIT", "chi phí được trừ"))
    out = await research(ToolGateway([ANSWER5, ANSWER5], answer=[fees]), retrieval, **V4)
    lanes = retrieval.queries[-3:]
    assert lanes[0] == "hóa đơn dịch vụ vận chuyển, chuyển phát hàng hóa"  # alone: the question drowned it
    assert lanes[1].startswith("hóa đơn phí A\n") and lanes[2].startswith("chi phí được trừ\n")
    tools = out["agent_searches"][0]["tools"]
    assert tools[0]["written"] == "hóa đơn phí giao hàng" and "written" not in tools[1]

    retrieval = AreaSearches()  # off: the searches as the model wrote them
    await research(ToolGateway([ANSWER5, ANSWER5], answer=[fees]), retrieval, tax_qa_agent_tax_scope_law_words=False,
                   **V4)
    assert retrieval.queries[-3].startswith("hóa đơn phí giao hàng\n")


V5 = {"tax_qa_agent_tax_scope_prompt_version": "v5"}


def law_review(items, asked, *searches, **steps):
    """items: (name, law words) pairs"""
    return {**item_review([], asked, *searches, **steps), "items": [{"name": n, "law_words": w} for n, w in items]}


def test_v5_items_carry_the_law_words_the_model_wrote_in_the_order_of_the_items():
    found = ItemLawReview.model_validate(law_review(
        [("khoản X", "dịch vụ  loại một"), ("khoản Y", ""), ("khoản X", "lặp lại")], "INVOICE",
        ("INVOICE", "hóa đơn khoản X"), ("INVOICE", "hóa đơn khoản Y")))
    assert found.named_items() == ["khoản X", "khoản Y"]
    assert found.item_law_words() == ["dịch vụ loại một", ""]  # spaces folded; a repeated name keeps the first words
    assert found.searches()[:2] == [("INVOICE", "hóa đơn khoản X"), ("INVOICE", "hóa đơn khoản Y")]
    wire = response_format_for(ItemLawReview)["json_schema"]
    assert wire["strict"] and list(wire["schema"]["properties"]) == ["items", "areas", "asked", "searches", "steps"]
    item = wire["schema"]["properties"]["items"]["items"]
    item = wire["schema"]["$defs"][item["$ref"].split("/")[-1]] if "$ref" in item else item
    assert list(item["properties"]) == ["name", "law_words"]
    with pytest.raises(ValidationError):  # v4 items (plain strings) are not v5 items
        ItemLawReview.model_validate(item_review(["khoản X"], "INVOICE", ("INVOICE", "a")))


async def test_v5_searches_each_item_in_the_model_law_words_and_never_in_the_table():
    retrieval = AreaSearches()
    # "phí giao hàng" and "phí thẻ" are both in the v4 table; v5 uses only what the model wrote
    fees = law_review([("phí giao hàng", "dịch vụ bưu chính"), ("phí thẻ", "")], "INVOICE",
                      ("INVOICE", "hóa đơn phí giao hàng"), ("INVOICE", "hóa đơn phí thẻ"), ("CIT", "chi phí được trừ"))
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[fees])
    out = await research(gateway, retrieval, **V5)
    lanes = retrieval.queries[-3:]
    assert lanes[0] == "hóa đơn dịch vụ bưu chính"  # alone, as with the table
    assert lanes[1].startswith("hóa đơn phí thẻ\n")  # no words: the model's own search, not the table's bank words
    assert not any("ngân hàng" in q or "chuyển phát" in q for q in retrieval.queries)
    tools = out["agent_searches"][0]["tools"]
    assert tools[0]["written"] == "hóa đơn phí giao hàng" and "written" not in tools[1]
    assert out["agent_searches"][0]["items"] == ["phí giao hàng", "phí thẻ"]

    retrieval = AreaSearches()  # the law words off: the searches as the model wrote them, as for v4
    await research(ToolGateway([ANSWER5, ANSWER5], answer=[fees]), retrieval, tax_qa_agent_tax_scope_law_words=False,
                   **V5)
    assert retrieval.queries[-3].startswith("hóa đơn phí giao hàng\n")


def test_v5_prompt_asks_for_the_law_words_without_examples_and_keeps_the_v4_steps():
    from app.prompts.registry import render_prompt

    codes = "\n".join(f"- {c}: {DESCRIPTIONS[c]}" for c in ALL_CODES if c != "OTHER")
    v4, _ = render_prompt("agent_tax_scope", "v4", codes=codes, company="{}", question="Q")
    v5, user = render_prompt("agent_tax_scope", "v5", codes=codes, company="{}", question="Q")
    assert "law_words" in v5 and "law_words" not in v4 and "Câu hỏi: Q" in user
    assert v5.split("Bước 2")[1] == v4.split("Bước 2")[1]  # areas, asked, searches and steps unchanged
    # none of the v4 table's everyday words is written into the rule
    assert not any(word in v5.lower() for word in ("phí thẻ", "đồng phục", "voucher", "giao hàng", "hết hạn"))


@pytest.mark.parametrize("text", ["cho hãng B thuê góc quầy",
                                  "cho thuê gian hàng", "cho thuê lại một ki-ốt"])
def test_premises_for_rent_are_searched_by_the_heading_of_the_list(text):
    assert legal_wording(text) == ["dịch vụ kinh doanh bất động sản, cho thuê nhà không để ở"]


@pytest.mark.parametrize("text", ["thuê nhân viên cửa hàng", "thuê máy lạnh cho cửa hàng",
                                  "cho thuê kệ", "Tiền thuê mặt bằng trả cho ông A",
                                  "trả cho ông A tiền thuê mặt bằng"])
def test_other_rents_and_sales_are_not_premises(text):
    assert legal_wording(text) == []


def test_v6_asks_when_the_invoice_is_made_and_changes_nothing_else():
    from app.prompts.registry import render_prompt

    v4, _ = render_prompt("agent_tax_scope", "v4", codes="-", company="{}", question="Q")
    v6, _ = render_prompt("agent_tax_scope", "v6", codes="-", company="{}", question="Q")
    added = [line for line in v6.splitlines() if line not in v4.splitlines()]
    assert len(added) == 2 and added[0].strip().startswith("Riêng INVOICE") and "thời điểm lập hóa đơn" in added[1]
    assert [line for line in v6.splitlines() if line not in added] == v4.splitlines()


def test_v6_runs_the_item_checklist_of_v4():
    assert SCOPE_REVIEWS["v6"] is SCOPE_REVIEWS["v4"]


def test_v7_keeps_v6_and_limits_a_question_on_the_rate_of_one_item():
    # 22/12: "is the VAT of Pepsi right?" was answered with CIT revenue and the time of the invoice as well
    from app.prompts.registry import render_prompt

    v6, _ = render_prompt("agent_tax_scope", "v6", codes="-", company="{}", question="Q")
    v7, _ = render_prompt("agent_tax_scope", "v7", codes="-", company="{}", question="Q")
    added = [line for line in v7.splitlines() if line not in v6.splitlines()]
    assert added[0].startswith("- Câu hỏi chỉ hỏi thuế suất") and "mọi lĩnh vực khác là \"no\"" in " ".join(added)
    assert "mọi bước ghi chuỗi rỗng" in " ".join(added)
    # every line of v6 is still there, in the same order (the step 5 line only goes on)
    kept = [line for line in v7.splitlines() if line not in added]
    assert [line for line in v6.splitlines() if line in kept] == kept
    assert SCOPE_REVIEWS["v7"] is SCOPE_REVIEWS["v4"]


class Companions(AreaSearches):
    """Every passage found brings the heading of its own document along, as an annex does."""

    async def expand_context(self, chunks, max_tokens=None, on_date=None, **kwargs):
        return [c for seed in chunks for c in (seed, replace(seed, chunk_id=seed.chunk_id + "-heading"))]


async def test_a_heading_that_comes_with_a_passage_does_not_take_the_place_of_the_next_passage():
    # 17/12: the heading of the first annex found was counted as the second passage, and the list that answered was cut
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[review(("VAT", "a"), ("CIT", "b"))])
    out = await research(gateway, Companions(), **V3)
    assert [c["chunk_id"] for c in out["agent_chunks"][1:]] == [
        "VAT1", "VAT1-heading", "VAT2", "VAT2-heading", "CIT1", "CIT1-heading", "CIT2", "CIT2-heading"]


class LongVat(AreaSearches):
    async def hybrid_search(self, query, keywords, **kwargs):
        rows = await super().hybrid_search(query, keywords, **kwargs)
        return [replace(r, token_count=1100 if r.chunk_id.startswith("VAT") else 100) for r in rows]

    async def passages_by_id(self, chunk_ids, on_date):
        return [r for code in ("VAT", "CIT", "INVOICE") for r in await self.hybrid_search("", [], tax_types=[code])
                if r.chunk_id in chunk_ids]


TIGHT = {"max_context_tokens": 0, "tax_qa_agent_extra_context_tokens": 3000}


@pytest.mark.parametrize(("prompt", "asked", "second"), [("v9", "VAT", True), ("v9", "CIT", False),
                                                          ("v8", "VAT", False)])
async def test_v9_what_was_asked_gets_its_second_passage_from_the_room_the_other_areas_left(prompt, asked, second):
    scope = item_review(["khoản A"], asked, ("VAT", "a"), ("CIT", "b"), ("INVOICE", "c"))
    out = await research(ToolGateway([ANSWER5, ANSWER5], answer=[scope]), LongVat(), **V4, **TIGHT,
                         tax_qa_agent_prompt_version=prompt)
    ids = {c["chunk_id"] for c in out["agent_chunks"]}
    assert {"VAT1", "CIT1", "CIT2", "INVOICE1", "INVOICE2"} <= ids and ("VAT2" in ids) is second


async def test_the_note_on_areas_leaves_out_duties_a_why_question_did_not_ask_for():
    gateway = ToolGateway([ANSWER5, ANSWER5], answer=[review(("VAT", "a"), ("CIT", "b"))])
    await research(gateway, AreaSearches(), **V3)
    note = gateway.turns[0]["messages"][1]["content"]
    assert "hỏi vì sao" in note and "chỉ kết luận lĩnh vực nào làm rõ lý do đó" in note
