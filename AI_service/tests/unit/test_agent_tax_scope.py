"""Plan 2026-11-22 item 10: a transaction that touches several taxes. FULL50 008, 030, 036, 037, 042 lacked a whole tax
the corpus holds (008 searched VAT only, never the CIT cost of destroyed goods; 036 searched CIT only, never the PIT of
a uniform given in kind). With the scope step on, code asks once which taxes the transaction touches, searches each by
its own tax code before the first turn, and tells the model to conclude on each."""

from app.modules.tax_qa.workflows.nodes import make_nodes
from app.shared.errors import LLMError
from app.tax_codes import DESCRIPTIONS
from tests.unit.test_agent_answer import ANSWER5, V5, SearchRetrieval, ToolGateway, agent_deps, agent_state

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
