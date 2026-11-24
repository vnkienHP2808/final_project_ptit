"""Corpus suggestions and what the corpus already holds (spec 2026-11-20-web-search §4.2, §4.5)."""

import pytest
from sqlalchemy import select

from app.infrastructure.persistence.chat_repository import get_or_create_session, messages_with_citations, save_exchange
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.consolidated_copies import consolidated_copies
from app.infrastructure.persistence.corpus_suggestion_repository import SqlAlchemyCorpusSuggestions
from app.infrastructure.persistence.models import CorpusSuggestion, LegalDocument

pytestmark = pytest.mark.integration


def row(number="20/2026/TT-BTC", url="https://thuvienphapluat.vn/a", kind="secondary", domain="thuvienphapluat.vn"):
    return {"document_number": number, "title": f"Thông tư {number}", "url": url, "domain": domain, "kind": kind}


async def rows(session_factory):
    async with session_factory() as session:
        return list(await session.scalars(select(CorpusSuggestion).order_by(CorpusSuggestion.first_seen_at)))


async def test_meeting_a_number_again_counts_it_and_an_official_page_replaces_a_secondary_one(session_factory):
    repo = SqlAlchemyCorpusSuggestions(session_factory)
    await repo.record([row()])
    await repo.record([row(url="https://vbpl.vn/b", kind="official", domain="vbpl.vn")])
    await repo.record([row(url="https://luatvietnam.vn/c")])  # secondary again: keeps the official page
    [only] = await rows(session_factory)
    assert only.seen_count == 3 and only.status == "open"
    assert (only.url, only.kind, only.domain) == ("https://vbpl.vn/b", "official", "vbpl.vn")
    assert only.last_seen_at >= only.first_seen_at


async def test_a_dismissed_number_stays_closed_and_an_ingested_one_opens_again(session_factory):
    repo = SqlAlchemyCorpusSuggestions(session_factory)
    await repo.record([row("1/2026/TT-BTC"), row("2/2026/TT-BTC")])
    by_number = {r.document_number: r.id for r in await rows(session_factory)}
    assert (await repo.update(by_number["1/2026/TT-BTC"], "dismissed", "không liên quan", 7))["handled_by"] == 7
    await repo.update(by_number["2/2026/TT-BTC"], "ingested", None, 7)
    await repo.record([row("1/2026/TT-BTC"), row("2/2026/TT-BTC")])
    states = sorted((r.document_number, r.status) for r in await rows(session_factory))
    assert states == [("1/2026/TT-BTC", "dismissed"), ("2/2026/TT-BTC", "ingested"), ("2/2026/TT-BTC", "open")]


async def test_a_page_filters_by_status_and_lists_the_most_met_first(session_factory):
    repo = SqlAlchemyCorpusSuggestions(session_factory)
    await repo.record([row("1/2026/TT-BTC"), row("2/2026/TT-BTC")])
    await repo.record([row("2/2026/TT-BTC")])
    page = await repo.page("open", 1, 1)
    assert page["total"] == 2 and [i["document_number"] for i in page["items"]] == ["2/2026/TT-BTC"]
    assert (await repo.page("dismissed", 1, 20))["total"] == 0 and (await repo.page(None, 2, 1))["items"]
    assert await repo.update("00000000-0000-0000-0000-000000000000", "dismissed", None, 1) is None


async def test_known_documents_are_the_held_ones_and_the_originals_kept_as_a_consolidated_copy(session_factory):
    async with session_factory() as session:
        session.add_all([
            LegalDocument(document_number="KD-ACTIVE", title="A", document_type="luat", minio_key="t/a",
                          status="active"),
            LegalDocument(document_number="KD-REVIEW", title="B", document_type="luat", minio_key="t/b",
                          status="in_review"),
            LegalDocument(document_number="KD-REJECTED", title="C", document_type="luat", minio_key="t/c",
                          status="rejected"),
        ])
        await session.commit()
    original = next(iter(consolidated_copies()))
    repo = PgVectorChunkRepository(session_factory)
    known = await repo.known_documents({"KD-ACTIVE", "KD-REVIEW", "KD-REJECTED", "KD-NONE", original})
    assert known == {"KD-ACTIVE", "KD-REVIEW", original}
    assert await repo.known_documents(set()) == set()


async def test_the_web_sources_of_an_answer_come_back_with_the_history(session_factory):
    sources = [{"label": "W1", "title": "Thông tư 20/2026/TT-BTC", "url": "https://vbpl.vn/a", "domain": "vbpl.vn",
                "kind": "official", "documents": [{"number": "20/2026/TT-BTC", "in_corpus": False}]}]
    async with session_factory() as db:
        chat = await get_or_create_session(db, "web-history", 7, {}, "Câu hỏi")
        await save_exchange(db, chat.id, "Câu hỏi", {"answer": "Trả lời", "web_sources": sources,
                                                     "_conversation_state": {"web_sources": sources}})
        await save_exchange(db, chat.id, "Câu khác", {"answer": "Không tìm web"})
        await db.commit()
        messages = await messages_with_citations(db, chat.id)
    assistant = [m for m in messages if m["role"] == "assistant"]
    assert assistant[0]["web_sources"] == sources and "web_sources" not in assistant[1]


async def test_many_numbers_in_one_answer_are_all_recorded(session_factory):
    # Live 22/11 web_02_b: 6 numbers in one call. From the 6th run of the prepared INSERT, Postgres switches to a
    # generic plan; a bound "status = $n" in ON CONFLICT ... WHERE then no longer matches the partial unique index.
    repo = SqlAlchemyCorpusSuggestions(session_factory)
    numbers = [f"{n}/2026/TT-BTC" for n in range(1, 9)]
    await repo.record([row(number) for number in numbers])
    await repo.record([row(number) for number in numbers])
    recorded = await rows(session_factory)
    assert sorted(r.document_number for r in recorded) == sorted(numbers)
    assert {r.seen_count for r in recorded} == {2}
