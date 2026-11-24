"""The "Tìm thêm trên web" button (23/11): offered under an answer whose corpus fell short, the user decides; the query
is written from the missing part, the results are references kept with the answer, never sources."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.config import Settings
from app.modules.tax_qa.application.ports import WebHit
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.chat import MessageRecord, SessionRecord
from app.modules.tax_qa.workflows.web_lookup import WebLookup, WebQuery
from app.shared.errors import AccessDenied, Conflict, LLMError, NotFound, ServiceUnavailable
from tests.unit.test_chat_application import FakeUnitOfWork
from tests.unit.test_product_chat import uow

DOMAINS = ["vbpl.vn", "thuvienphapluat.vn"]
ON = {"tax_qa_web_search_on_request": True, "web_search_domains": DOMAINS, "tavily_api_key": "test-key"}
HITS = [WebHit("Nghị định 81/2018/NĐ-CP quy định chi tiết Luật Thương mại về hoạt động xúc tiến thương mại",
               "https://vbpl.vn/a", "mức giảm giá tối đa"),
        WebHit("Nghị quyết 12/2026/NQ-HĐND Hải Phòng", "https://vbpl.vn/b", ""),
        WebHit("Lừa đảo", "https://vbpl.vn.evil.com/c", "Thông tư 1/2099/TT-FAKE")]
QUESTION = "Siêu thị giảm giá khuyến mại tối đa bao nhiêu phần trăm?"
MISSING = ["mức giảm giá tối đa khi khuyến mại theo pháp luật thương mại"]


class FakeWeb:
    def __init__(self, hits=HITS, fail=False):
        self.hits, self.fail, self.calls = hits, fail, []

    async def search(self, query, domains, limit, timeout_s):
        self.calls.append({"query": query, "domains": domains})
        if self.fail:
            from app.shared.errors import WebSearchError
            raise WebSearchError("down")
        return self.hits


class Known:
    async def known_documents(self, numbers):
        return set()


def lookup(web=None, written="Nghị định quy định mức giảm giá tối đa khuyến mại", store=None, **settings):
    gateway = SimpleNamespace(structured_completion=AsyncMock(
        side_effect=written if isinstance(written, Exception) else None,
        return_value=None if isinstance(written, Exception) else WebQuery(query=written)))
    deps = SimpleNamespace(settings=Settings(_env_file=None, **{**ON, **settings}), gateway=gateway,
                           web_search=web if web is not None else FakeWeb(), retrieval=Known(),
                           corpus_suggestions=store)
    return WebLookup(deps), gateway


async def test_the_model_writes_the_query_from_the_missing_part_and_code_searches():
    store = SimpleNamespace(record=AsyncMock())
    web = FakeWeb()
    finder, gateway = lookup(web, store=store)
    out = await finder.search(QUESTION, MISSING, [])
    task, system, user = gateway.structured_completion.call_args.args[:3]
    assert task == "summary" and QUESTION in user and MISSING[0] in user
    assert [c["query"] for c in web.calls] == ["Nghị định quy định mức giảm giá tối đa khuyến mại"]
    assert web.calls[0]["domains"] == DOMAINS
    assert out["query_from"] == "model"
    assert [s["url"] for s in out["web_sources"]] == ["https://vbpl.vn/a", "https://vbpl.vn/b"]  # host checked again
    assert out["missing_documents"] == ["12/2026/NQ-HĐND", "81/2018/NĐ-CP"]
    # a provincial resolution is a reference, never a corpus suggestion
    assert [r["document_number"] for r in store.record.call_args.args[0]] == ["81/2018/NĐ-CP"]


async def test_without_a_written_query_the_missing_part_is_searched():
    web = FakeWeb()
    finder, _ = lookup(web, written=LLMError("down"))
    out = await finder.search(QUESTION, MISSING, [])
    assert [c["query"] for c in web.calls] == [MISSING[0]] and out["query_from"] == "missing"


async def test_a_query_with_company_data_or_a_failed_provider_finds_nothing():
    web = FakeWeb()
    finder, _ = lookup(web, written="lệ phí công ty MST 0101234567")
    out = await finder.search(QUESTION, MISSING, [])
    assert web.calls == [] and out["web_sources"] == [] and out["failed"] == "company_data"
    finder, _ = lookup(FakeWeb(fail=True))
    assert (await finder.search(QUESTION, MISSING, []))["failed"] == "provider"


def test_the_button_is_ready_only_when_on_with_a_key_and_domains():
    assert lookup()[0].ready
    for off in ({"tax_qa_web_search_on_request": False}, {"tavily_api_key": ""}, {"web_search_domains": []}):
        assert not lookup(**off)[0].ready


# --------------------------------------------------------------------------- the chat service

def answer_uow(state, owner=7, role="assistant"):
    return FakeUnitOfWork(SimpleNamespace(
        get_session=AsyncMock(return_value=SessionRecord("s", owner, "Title", "active", {})),
        get_message=AsyncMock(return_value=MessageRecord("m", "s", role, "Trả lời", "none", None)),
        question_for=AsyncMock(return_value=QUESTION),
        conversation_state=AsyncMock(return_value=state),
        update_conversation_state=AsyncMock()))


FOUND = {"query": "q", "query_from": "model", "missing_documents": ["81/2018/NĐ-CP"],
         "web_sources": [{"label": "W1", "title": "Nghị định 81/2018/NĐ-CP", "url": "https://vbpl.vn/a",
                          "domain": "vbpl.vn", "kind": "official",
                          "documents": [{"number": "81/2018/NĐ-CP", "in_corpus": False}]}]}


def finder(ready=True, found=FOUND):
    return SimpleNamespace(ready=ready, search=AsyncMock(return_value=found))


async def test_the_owner_searches_once_and_the_results_stay_with_the_answer():
    database = answer_uow({"web_offer": {"missing": MISSING},
                           "product_selection": {"products": [{"variants": [{"sku": "TEA-1"}]}]}})
    web = finder()
    service = ChatService(lambda: database, AsyncMock(), 4, web_lookup=web)
    out = await service.web_search("s", "m", 7)
    assert web.search.call_args.args[:3] == (QUESTION, MISSING, ["TEA-1"])  # the SKUs never leave
    assert out == {"message_id": "m", "web_sources": FOUND["web_sources"], "missing_documents": ["81/2018/NĐ-CP"]}
    saved = database.chat.update_conversation_state.call_args.args
    assert saved[0] == "m" and saved[1]["web_sources"] == FOUND["web_sources"]
    assert saved[1]["web_lookup"]["query"] == "q"
    database.save_trace.assert_awaited()


async def test_an_answer_already_searched_returns_its_results_without_a_new_search():
    database = answer_uow({"web_offer": {"missing": MISSING}, "web_sources": FOUND["web_sources"]})
    web = finder()
    out = await ChatService(lambda: database, AsyncMock(), 4, web_lookup=web).web_search("s", "m", 7)
    assert out["web_sources"] == FOUND["web_sources"] and web.search.await_count == 0


@pytest.mark.parametrize("state,owner,role,ready,error", [
    ({}, 7, "assistant", True, Conflict),                                   # no "Nguồn trong kho chưa có" line
    ({"web_offer": {"missing": MISSING}}, 8, "assistant", True, AccessDenied),  # another user's conversation
    ({"web_offer": {"missing": MISSING}}, 7, "user", True, NotFound),       # not an answer
    ({"web_offer": {"missing": MISSING}}, 7, "assistant", False, ServiceUnavailable),  # web off or no key
])
async def test_refusals(state, owner, role, ready, error):
    database = answer_uow(state, owner=owner, role=role)
    with pytest.raises(error):
        await ChatService(lambda: database, AsyncMock(), 4, web_lookup=finder(ready)).web_search("s", "m", 7)


async def test_an_answer_with_a_missing_line_offers_the_button_and_keeps_what_was_missing():
    workflow = AsyncMock(return_value={"answer": "Trả lời", "needs_expert": True, "_web_missing": MISSING,
                                       "_conversation_state": {"requests": []}})
    for web, offered in ((finder(), True), (finder(ready=False), False), (None, False)):
        database = uow()
        result = await ChatService(lambda d=database: d, workflow, 4, web_lookup=web).ask("s", QUESTION, {}, 7)
        saved = database.chat.save_exchange.call_args.args[2]["_conversation_state"]
        assert result.get("web_search_available", False) is offered
        assert ("web_offer" in saved) is offered and "_web_missing" not in result
        if offered:
            assert saved["web_offer"] == {"missing": MISSING}


async def test_an_answer_that_already_searched_the_web_offers_no_button():
    workflow = AsyncMock(return_value={"answer": "Trả lời", "_web_missing": MISSING,
                                       "web_sources": FOUND["web_sources"], "_conversation_state": {"requests": []}})
    result = await ChatService(lambda: uow(), workflow, 4, web_lookup=finder()).ask("s", QUESTION, {}, 7)
    assert "web_search_available" not in result
