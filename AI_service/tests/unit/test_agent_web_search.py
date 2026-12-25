"""search_web in the v5 agent loop (spec 2026-11-20-web-search §3, §4.2–4.4): offered only once the corpus fell
short, never a source, the missing documents suggested for the corpus."""

from unittest.mock import AsyncMock

from app.entrypoints.schemas import ChatResponse
from app.modules.tax_qa.application.ports import WebHit
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.retrieval import RetrievalService
from app.modules.tax_qa.workflows.agent_answer import AgentTurn, quoted_chunks, verify_statements
from app.modules.tax_qa.workflows.nodes import make_nodes
from app.modules.tax_qa.workflows.nodes.agent import WEB_CAVEAT, WEB_LIMIT
from app.modules.tax_qa.workflows.nodes.jev import JevRetrieval
from app.modules.tax_qa.workflows.web_tools import WEB_FAILED
from app.shared.errors import LLMError, RetrievalError, WebSearchError
from tests.unit.test_agent_answer import (
    ANSWER,
    ANSWER5,
    CONTENT,
    INVOICE_Q,
    V5,
    ArticleRetrieval,
    SearchRetrieval,
    ToolGateway,
    agent_deps,
    agent_state,
    answer,
    call,
    chunk,
    st,
    tool_messages,
    turn,
)
from tests.unit.test_product_chat import uow
from tests.unit.test_tax_qa_graph import retrieved

DOMAINS = ["vbpl.vn", "thuvienphapluat.vn"]
WEB = {**V5, "tax_qa_agent_tools": ["search_law", "read_article", "search_web"], "web_search_domains": DOMAINS,
       "web_search_secondary_domains": ["thuvienphapluat.vn"], "tavily_api_key": "test-key"}
HITS = [WebHit("Thông tư 20/2026/TT-BTC về hóa đơn", "https://vbpl.vn/a", "sửa đổi Thông tư 99/2099/TT-TEST"),
        WebHit("Lừa đảo", "https://vbpl.vn.evil.com/b", "Thông tư 1/2099/TT-FAKE")]
NOTHING = [call("search_law", query="hóa đơn 2026", tax_type=None)]


class FakeWeb:
    def __init__(self, hits=HITS, fail=False):
        self.hits, self.fail, self.calls = hits, fail, []

    async def search(self, query, domains, limit, timeout_s):
        self.calls.append({"query": query, "domains": domains, "limit": limit, "timeout_s": timeout_s})
        if self.fail:
            raise WebSearchError("down")
        return self.hits


class FakeStore:
    def __init__(self, fail=False):
        self.rows, self.fail = [], fail

    async def record(self, entries):
        if self.fail:
            raise RuntimeError("db down")
        self.rows += entries


class Corpus(SearchRetrieval):
    """A search that finds only what the context holds; the corpus holds 99/2099/TT-TEST."""

    def __init__(self, known_fails=False):
        super().__init__()
        self.known_fails = known_fails

    async def hybrid_search(self, query, keywords, **kwargs):
        self.queries.append(query)
        return [retrieved("k1", .9, content=CONTENT)]

    async def known_documents(self, numbers):
        if self.known_fails:
            raise RetrievalError("down")
        return {n for n in numbers if n == "99/2099/TT-TEST"}


class CorpusArticles(ArticleRetrieval):
    async def known_documents(self, numbers):
        return {n for n in numbers if n == "99/2099/TT-TEST"}


async def research(gateway, retrieval=None, web=None, store=None, state=None, **settings):
    deps = agent_deps(gateway, retrieval or Corpus(), **{**WEB, **settings})
    deps.web_search, deps.corpus_suggestions = web, store
    return await make_nodes(deps, None)["agent_research"](state or agent_state())


async def test_web_is_offered_only_after_a_search_added_nothing_and_its_results_are_no_sources():
    web, store = FakeWeb(), FakeStore()
    gateway = ToolGateway([NOTHING, [call("search_web", query="thông tư hóa đơn 2026")], ANSWER5])
    out = await research(gateway, web=web, store=store)
    assert gateway.turns[0]["tools"] == ["search_law", "read_article"]
    assert gateway.turns[1]["tools"] == ["search_law", "read_article", "search_web"]
    assert "search_web" not in gateway.turns[2]["tools"]  # one call per turn, then the tool is gone
    assert web.calls == [{"query": "thông tư hóa đơn 2026", "domains": DOMAINS, "limit": 5, "timeout_s": 6.0}]
    sent = tool_messages(gateway.turns[2])[-1]["content"]
    assert sent.startswith("Kết quả web") and "[W1]" in sent and "evil.com" not in sent
    assert "20/2026/TT-BTC (chưa có trong kho)" in sent and "99/2099/TT-TEST (có trong kho)" in sent
    assert [c["label"] for c in out["agent_chunks"]] == ["C1"]  # nothing from the web joins the sources
    [entry] = out["agent_web"]
    assert entry["label"] == "W1" and entry["kind"] == "official"
    assert store.rows == [{"document_number": "20/2026/TT-BTC", "title": "Thông tư 20/2026/TT-BTC về hóa đơn",
                           "url": "https://vbpl.vn/a", "domain": "vbpl.vn", "kind": "official"}]
    logged = out["agent_searches"][1]["tools"][0]
    assert logged["tool"] == "search_web" and logged["kept"] == 1 and logged["dropped_domain"] == 1


async def test_a_document_the_corpus_lacks_opens_the_web():
    gateway = ToolGateway([[call("read_article", document_number="99/2099/TT-TEST", article=8, clause=None)],
                           [call("search_web", query="Thông tư 99/2099/TT-TEST Điều 8")], ANSWER5])
    await research(gateway, CorpusArticles(), web=FakeWeb())
    assert gateway.turns[1]["tools"][-1] == "search_web"


async def test_a_search_that_added_a_passage_keeps_the_web_closed():
    gateway = ToolGateway([[call("search_law", query="hồ sơ", tax_type=None)], ANSWER5])
    await research(gateway, SearchRetrieval(), web=FakeWeb())
    assert all("search_web" not in t["tools"] for t in gateway.turns)


async def test_a_web_call_before_the_tool_is_offered_is_refused_without_a_search():
    web = FakeWeb()
    gateway = ToolGateway([[call("search_web", query="x")], ANSWER5])
    await research(gateway, web=web)
    assert tool_messages(gateway.turns[1])[0]["content"].startswith("Lỗi: không có công cụ search_web")
    assert web.calls == []


async def test_a_second_web_call_in_the_same_turn_is_skipped():
    web = FakeWeb()
    gateway = ToolGateway([NOTHING, [call("search_web", "w1", query="a"), call("search_web", "w2", query="b")],
                           ANSWER5])
    await research(gateway, web=web)
    sent = {m["tool_call_id"]: m["content"] for m in tool_messages(gateway.turns[2])}
    assert sent["w2"] == WEB_LIMIT and len(web.calls) == 1


async def test_a_failed_web_search_is_told_back_and_the_turn_goes_on():
    gateway = ToolGateway([NOTHING, [call("search_web", query="a")], ANSWER5])
    out = await research(gateway, web=FakeWeb(fail=True))
    assert tool_messages(gateway.turns[2])[-1]["content"] == WEB_FAILED
    assert out["agent_web"] == [] and out["agent_turn"] == ANSWER


async def test_a_query_with_company_data_never_leaves():
    web = FakeWeb()
    gateway = ToolGateway([NOTHING, [call("search_web", query="MST 0101234567 nộp thuế gì")], ANSWER5])
    await research(gateway, web=web)
    assert "mã số" in tool_messages(gateway.turns[2])[-1]["content"] and web.calls == []


async def test_a_failed_suggestion_write_never_costs_the_answer():
    gateway = ToolGateway([NOTHING, [call("search_web", query="a")], ANSWER5])
    out = await research(gateway, web=FakeWeb(), store=FakeStore(fail=True))
    assert out["agent_turn"] == ANSWER and len(out["agent_web"]) == 1


async def test_an_unknown_corpus_suggests_nothing():
    store = FakeStore()
    gateway = ToolGateway([NOTHING, [call("search_web", query="a")], ANSWER5])
    out = await research(gateway, Corpus(known_fails=True), web=FakeWeb(), store=store)
    assert {d["in_corpus"] for d in out["agent_web"][0]["documents"]} == {None} and store.rows == []
    assert "chưa rõ có trong kho" in tool_messages(gateway.turns[2])[-1]["content"]


async def test_without_a_key_a_domain_list_or_a_provider_the_web_is_never_offered():
    for settings, web in [({"tavily_api_key": None}, FakeWeb()), ({"web_search_domains": []}, FakeWeb()),
                          ({}, None), ({"tax_qa_agent_tools": ["search_law"]}, FakeWeb())]:
        gateway = ToolGateway([NOTHING, NOTHING, ANSWER5])
        await research(gateway, web=web, **settings)
        assert all("search_web" not in t["tools"] for t in gateway.turns), settings


async def test_a_draft_with_missing_law_opens_the_web_for_the_first_tool_turn():
    gateway = ToolGateway([answer(statements=ANSWER["statements"], missing=["thông tư mới về hóa đơn"]),
                           [call("search_web", query="thông tư hóa đơn 2026")], ANSWER5])
    out = await research(gateway, web=FakeWeb(), tax_qa_agent_draft_first=True)
    assert gateway.turns[1]["tools"][-1] == "search_web" and len(out["agent_web"]) == 1


def test_a_statement_citing_a_web_result_is_dropped():
    chunks = quoted_chunks([chunk()])
    kept, dropped = verify_statements(AgentTurn.model_validate(turn(statements=[
        st("Theo trang web.", ("W1", 1)), st("Có hóa đơn thì được khấu trừ.", ("C1", INVOICE_Q)),
        st("Lẫn cả hai.", ("C1", INVOICE_Q), ("w1", 1))])), chunks, "q")
    assert [s["text"] for s in kept] == ["Có hóa đơn thì được khấu trừ."]
    assert [d["reason"] for d in dropped] == ["web_evidence", "web_evidence"]


async def test_the_answer_lists_the_web_sources_apart_with_a_caveat_for_a_missing_document():
    deps = agent_deps(ToolGateway([]), Corpus(), **WEB)
    entry = {"label": "W1", "title": "Thông tư 20/2026/TT-BTC", "url": "https://vbpl.vn/a", "domain": "vbpl.vn",
             "kind": "official", "snippet": "trích đoạn",
             "documents": [{"number": "20/2026/TT-BTC", "in_corpus": False}]}
    state = agent_state(agent_chunks=quoted_chunks([chunk()]), agent_turn=ANSWER, agent_kept=[], agent_dropped=[],
                        agent_review=None, agent_searches=[], agent_web=[entry])
    out = (await make_nodes(deps, None)["agent_respond"](state))["response"]
    assert out["web_sources"] == [{k: v for k, v in entry.items() if k != "snippet"}]
    assert WEB_CAVEAT in out["caveats"] and not out["citations"]
    assert out["citation_check"]["web"] == {"results": 1, "missing_documents": ["20/2026/TT-BTC"]}
    plain = await make_nodes(deps, None)["agent_respond"]({**state, "agent_web": []})
    assert "web_sources" not in plain["response"] and WEB_CAVEAT not in plain["response"]["caveats"]


async def test_the_web_sources_are_returned_and_kept_with_the_message():
    sources = [{"label": "W1", "title": "T", "url": "https://vbpl.vn/a", "domain": "vbpl.vn", "kind": "official",
                "documents": [{"number": "20/2026/TT-BTC", "in_corpus": False}]}]
    database = uow()
    workflow = AsyncMock(return_value={"answer": "A", "needs_expert": False, "web_sources": sources,
                                      "_conversation_state": {"requests": []}})
    result = await ChatService(lambda: database, workflow, 4).ask("s", "Câu hỏi", {}, 7)
    saved = database.chat.save_exchange.call_args.args[2]["_conversation_state"]
    assert saved["web_sources"] == sources and result["web_sources"] == sources
    shown = ChatResponse.model_validate({**result, "confidence": 0.8, "intent": "tax_question", "trace_id": "t"})
    assert shown.web_sources[0].documents[0].in_corpus is False
    assert ChatResponse.model_validate({**result, "web_sources": None, "confidence": 0.8, "intent": "x",
                                        "trace_id": "t"}).web_sources is None


# ---- plan 2026-11-22 item 5: a tax the corpus has no code for (OTHER) gets the web from code before the first turn.
# WEB_SEARCH_20261122: web_02/03/05 (BVMT, import duty, non-farm land) were OTHER 6/6 turns and the model never called
# the web; 0/92 turns the corpus answers were OTHER (coverage_probe.py; embedding closeness had AUROC 0.42).
FIRST = {"tax_qa_agent_web_for_unclassified_tax": True}


WRITTEN = [call("search_web", query="Luật thuế bảo vệ môi trường túi ni lông")]


async def test_an_unclassified_tax_gets_the_web_from_code_before_the_first_turn():
    web, store = FakeWeb(), FakeStore()
    gateway = ToolGateway([WRITTEN, ANSWER5])
    out = await research(gateway, web=web, store=store, state=agent_state(tax_type="OTHER"), **FIRST)
    # the model writes the query (by document name), offered only search_web and made to call it
    assert gateway.turns[0]["tools"] == ["search_web"] and gateway.turns[0]["tool_choice"] == "required"
    assert [c["query"] for c in web.calls] == ["Luật thuế bảo vệ môi trường túi ni lông"]
    first = gateway.turns[1]["messages"][1]["content"]
    assert "Kết quả web" in first and "[W1]" in first and "không phải nguồn" in first
    assert "search_web" not in gateway.turns[1]["tools"]  # the one call of the turn is spent
    logged = out["agent_searches"][0]
    assert logged["round"] == 0 and logged["auto"] == "unclassified_tax" and logged["query_from"] == "model"
    assert logged["tools"][0]["tool"] == "search_web"
    assert [r["document_number"] for r in store.rows] == ["20/2026/TT-BTC"]
    assert [e["label"] for e in out["agent_web"]] == ["W1"]


async def test_without_a_written_query_the_question_is_searched():
    for first_step in (ANSWER5, LLMError("down"), [call("search_law", query="x", tax_type=None)]):
        web = FakeWeb()
        out = await research(ToolGateway([first_step, ANSWER5]), web=web, store=FakeStore(),
                             state=agent_state(tax_type="OTHER"), **FIRST)
        assert [c["query"] for c in web.calls] == ["Hàng hết hạn tiêu hủy cần hồ sơ gì?"]
        assert out["agent_searches"][0]["query_from"] == "question"


async def test_the_web_is_not_called_by_code_when_off_classified_or_unavailable():
    for state, settings in [(agent_state(tax_type="OTHER"), {}),                       # flag off
                            (agent_state(tax_type="VAT"), FIRST),                      # a tax the corpus covers
                            (agent_state(tax_type="OTHER"), {**FIRST, "tavily_api_key": ""})]:  # no provider
        web = FakeWeb()
        await research(ToolGateway([ANSWER5]), web=web, store=FakeStore(), state=state, **settings)
        assert web.calls == []


async def test_a_query_with_company_data_is_not_sent_by_code_either():
    web = FakeWeb()
    written = [call("search_web", query="thuế đất công ty MST 0101234567")]
    out = await research(ToolGateway([written, ANSWER5]), web=web, store=FakeStore(),
                         state=agent_state(tax_type="OTHER"), **FIRST)
    assert web.calls == [] and out["agent_searches"][0]["tools"][0]["refused"] == "company_data"


async def test_the_jev_wrapper_forwards_known_documents():
    """22/11: with JEV on, the wrapper had no known_documents, so every web document read "chưa có trong kho" and
    109/2025/UBTVQH15, held by the corpus, became a corpus suggestion."""

    class Repo:
        async def known_documents(self, numbers):
            return {n for n in numbers if n == "109/2025/UBTVQH15"}

    wrapper = JevRetrieval(RetrievalService(Repo(), None), None, None, None)
    assert await wrapper.known_documents({"109/2025/UBTVQH15", "579/2018/UBTVQH14"}) == {"109/2025/UBTVQH15"}
    assert await JevRetrieval(object(), None, None, None).known_documents({"1/2099/TT-X"}) == set()


PROVINCIAL = "Điều 9. Lệ phí\nMức thu lệ phí đăng ký do Hội đồng nhân dân cấp tỉnh quy định."


class ProvincialSearch(SearchRetrieval):
    """A search that adds a passage leaving its figure to the provincial council (web_06, 0 USD checks 23/11)."""

    async def hybrid_search(self, query, keywords, **kwargs):
        self.queries.append(query)
        return [retrieved("k1", .9, content=CONTENT), retrieved("k9", .9, path="Điều 9", content=PROVINCIAL)]

    async def known_documents(self, numbers):
        return {n for n in numbers if n == "99/2099/TT-TEST"}


FEE_SEARCH = [call("search_law", query="lệ phí đăng ký hộ kinh doanh", tax_type=None)]
FEE_QUERY = [call("search_web", query="nghị quyết HĐND tỉnh lệ phí đăng ký hộ kinh doanh")]


async def test_a_passage_leaving_the_rule_to_the_province_gets_the_web_from_code():
    """PROVINCIAL_WEB_20261123: offered search_web after such a passage, the model searched the corpus again (0/2);
    so code calls the web, the model only writes the query."""
    web, store = FakeWeb(), FakeStore()
    gateway = ToolGateway([FEE_SEARCH, FEE_QUERY, ANSWER5])
    out = await research(gateway, ProvincialSearch(), web=web, store=store, tax_qa_agent_web_on_provincial_rule=True)
    writer = gateway.turns[1]
    assert writer["tools"] == ["search_web"] and writer["tool_choice"] == "required"
    assert "giao việc quy định cho Hội đồng nhân dân cấp tỉnh" in writer["messages"][-1]["content"]
    assert [c["query"] for c in web.calls] == ["nghị quyết HĐND tỉnh lệ phí đăng ký hộ kinh doanh"]
    told = tool_messages(gateway.turns[2])[-1]["content"]
    assert "Hội đồng nhân dân" in told and "[W1]" in told and "không phải nguồn" in told
    assert "search_web" not in gateway.turns[2]["tools"]  # the one call of the turn is spent
    logged = [e for e in out["agent_searches"] if e.get("auto")]
    assert [(e["round"], e["auto"], e["query_from"]) for e in logged] == [(1, "provincial_rule", "model")]
    assert "Hội đồng nhân dân cấp tỉnh quy định" in logged[0]["rule"]  # the matched sentence, for the trace
    assert [r["document_number"] for r in store.rows] == ["20/2026/TT-BTC"]


async def test_the_provincial_rule_calls_no_web_when_off_unavailable_or_already_searched():
    cases = [({"tax_qa_agent_web_on_provincial_rule": False}, agent_state()),
             ({"tax_qa_agent_web_on_provincial_rule": True, "tavily_api_key": ""}, agent_state()),
             ({"tax_qa_agent_web_on_provincial_rule": True, **FIRST}, agent_state(tax_type="OTHER"))]
    for settings, state in cases:
        web = FakeWeb()
        other = state.get("tax_type") == "OTHER"
        script = [WRITTEN, FEE_SEARCH, ANSWER5] if other else [FEE_SEARCH, ANSWER5]
        out = await research(ToolGateway(script), ProvincialSearch(), web=web, store=FakeStore(), state=state,
                             **settings)
        assert len(web.calls) == (1 if other else 0)  # one web call per turn, spent by the unclassified-tax rule
        assert not [e for e in out["agent_searches"] if e.get("auto") == "provincial_rule"]


async def test_without_a_written_query_the_provincial_web_searches_the_question():
    web = FakeWeb()
    out = await research(ToolGateway([FEE_SEARCH, LLMError("down"), ANSWER5]), ProvincialSearch(), web=web,
                         store=FakeStore(), tax_qa_agent_web_on_provincial_rule=True)
    assert [c["query"] for c in web.calls] == ["Hàng hết hạn tiêu hủy cần hồ sơ gì?"]
    assert [e["query_from"] for e in out["agent_searches"] if e.get("auto")] == ["question"]
