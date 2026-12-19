"""Per-account memory on Postgres + pgvector (migrations 0010, 0011): strictly scoped by user, superseded on update,
kept when its source chat is deleted (research 2026-11-17 §4.4)."""

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError

from app.infrastructure.persistence.memory_repository import SqlAlchemyMemoryRepository
from app.infrastructure.persistence.models import ChatMessage, ChatSession, UserMemory


def vec(*hot: int) -> list[float]:
    v = [0.0] * 1024
    for i in hot:
        v[i] = 1.0
    return v


async def test_memory_is_scoped_by_user_and_updates_supersede(session_factory):
    repo = SqlAlchemyMemoryRepository(session_factory)
    old = await repo.add(1, "preference", "Trả lời ngắn", embedding=vec(0))
    new = await repo.add(1, "preference", "Trả lời ngắn, có bảng", embedding=vec(0, 1), replaces=[old])
    await repo.add(2, "preference", "Trả lời dài", embedding=vec(0))
    assert [r["id"] for r in await repo.active(1)] == [new]
    near = await repo.nearest(1, vec(0), ("preference",), 5, 0.5)
    assert [r["id"] for r in near] == [new] and 0 < near[0]["distance"] < 0.5
    # another account can neither read, edit nor delete it
    assert [r["content"] for r in await repo.active(2)] == ["Trả lời dài"]
    assert not await repo.edit(2, new, "x", None)
    assert await repo.delete(2, new) == 0
    async with session_factory() as s:
        replaced = await s.get(UserMemory, old)
        assert (replaced.status, replaced.superseded_by) == ("superseded", new)
    assert await repo.delete(1) == 2  # all of user 1, superseded history included
    assert await repo.active(1) == [] and len(await repo.active(2)) == 1


async def test_memory_is_on_by_default_and_can_be_turned_off(session_factory):
    repo = SqlAlchemyMemoryRepository(session_factory)
    assert await repo.enabled(7) is True
    await repo.set_enabled(7, False)
    assert await repo.enabled(7) is False
    await repo.set_enabled(7, True)
    assert await repo.enabled(7) is True


async def test_expert_cases_are_found_by_meaning_and_replaced_per_answer(session_factory):
    repo = SqlAlchemyMemoryRepository(session_factory)
    async with session_factory() as s:
        s.add(ChatSession(id="s-case", user_id=1, title="t", status="active", company_context={}))
        await s.flush()  # no ORM relationship orders the inserts
        s.add(ChatMessage(id="00000000-0000-0000-0000-0000000000a1", session_id="s-case", role="assistant",
                          content="sai"))
        await s.commit()
    mid = "00000000-0000-0000-0000-0000000000a1"
    await repo.add_case(mid, "Khách trả hàng?", "sai", "Lập hóa đơn điều chỉnh", "lý do", 9, vec(5))
    await repo.add_case(mid, "Khách trả hàng?", "sai", "Lập hóa đơn điều chỉnh giảm", "lý do", 9, vec(5))
    found = await repo.nearest_cases(vec(5), 2, 0.16)
    assert [c["corrected_answer"] for c in found] == ["Lập hóa đơn điều chỉnh giảm"]
    assert await repo.nearest_cases(vec(6), 2, 0.16) == []


async def test_deleting_the_source_chat_keeps_the_memory(session_factory):
    repo = SqlAlchemyMemoryRepository(session_factory)
    async with session_factory() as s:
        s.add(ChatSession(id="s-src", user_id=1, title="t", status="active", company_context={}))
        await s.flush()
        s.add(ChatMessage(id="00000000-0000-0000-0000-0000000000b1", session_id="s-src", role="user", content="hi"))
        await s.commit()
    kept = await repo.add(1, "fact", "Có 2 chi nhánh", source_message_id="00000000-0000-0000-0000-0000000000b1")
    async with session_factory() as s:
        await s.execute(delete(ChatSession).where(ChatSession.id == "s-src"))
        await s.commit()
        memory = await s.scalar(select(UserMemory).where(UserMemory.id == kept))
        assert memory is not None and memory.source_message_id is None


async def test_schema_rejects_unknown_kinds(session_factory):
    async with session_factory() as s:
        with pytest.raises(IntegrityError):
            await s.execute(text("INSERT INTO user_memories (id, user_id, kind, content) "
                                 "VALUES (gen_random_uuid(), 1, 'secret', 'x')"))


async def test_question_for_finds_the_question_an_answer_replied_to(session_factory):
    """Assistant answers keep no reply_to link: feedback and expert cases find the question by order (live 17/11)."""
    from datetime import UTC, datetime, timedelta

    from app.infrastructure.persistence.chat_repository import SqlAlchemyChatRepository

    t0 = datetime(2026, 11, 17, 1, 0, tzinfo=UTC)
    async with session_factory() as s:
        s.add(ChatSession(id="s-q", user_id=1, title="t", status="active", company_context={}))
        await s.flush()
        s.add_all([
            ChatMessage(id="00000000-0000-0000-0000-0000000000c1", session_id="s-q", role="user", content="Câu 1",
                        created_at=t0),
            ChatMessage(id="00000000-0000-0000-0000-0000000000c2", session_id="s-q", role="assistant",
                        content="Đáp 1", created_at=t0 + timedelta(seconds=5)),
            ChatMessage(id="00000000-0000-0000-0000-0000000000c3", session_id="s-q", role="user", content="Câu 2",
                        created_at=t0 + timedelta(seconds=9)),
            ChatMessage(id="00000000-0000-0000-0000-0000000000c4", session_id="s-q", role="assistant",
                        content="Đáp 2", created_at=t0 + timedelta(seconds=14)),
        ])
        await s.commit()
        repo = SqlAlchemyChatRepository(s)
        assert await repo.question_for("00000000-0000-0000-0000-0000000000c2") == "Câu 1"
        assert await repo.question_for("00000000-0000-0000-0000-0000000000c4") == "Câu 2"
        assert await repo.question_for("00000000-0000-0000-0000-0000000000ff") is None



async def _two_conversations(session_factory, user_id=1):
    from datetime import UTC, datetime, timedelta

    t0 = datetime(2026, 11, 15, 8, tzinfo=UTC)
    async with session_factory() as s:
        for sid, title in (("s-a", "Thuế quý 3"), ("s-b", "Hóa đơn trả hàng"), ("s-x", "Của người khác")):
            s.add(ChatSession(id=sid, user_id=user_id if sid != "s-x" else 99, title=title, status="active",
                              company_context={}))
        await s.flush()
        rows = [("e1", "s-a", "user", "Tính thuế quý 3", 0, vec(1)), ("e2", "s-a", "assistant", "Đáp quý 3", 5, None),
                ("e3", "s-b", "user", "Khách trả hàng thì sao?", 60, vec(2)),
                ("e4", "s-b", "assistant", "Lập hóa đơn điều chỉnh", 65, None),
                ("e5", "s-x", "user", "Khách trả hàng?", 70, vec(2))]
        for key, sid, role, content, sec, emb in rows:
            s.add(ChatMessage(id=f"00000000-0000-0000-0000-0000000000{key}", session_id=sid, role=role,
                              content=content, created_at=t0 + timedelta(seconds=sec), embedding=emb))
        await s.commit()


async def test_v2_recent_questions_sessions_and_past_exchanges_stay_with_their_user(session_factory):
    repo = SqlAlchemyMemoryRepository(session_factory)
    await _two_conversations(session_factory)
    questions = await repo.recent_user_questions(1, 10)
    assert [q["content"] for q in questions] == ["Khách trả hàng thì sao?", "Tính thuế quý 3"]
    assert await repo.count_user_questions(1) == 2
    sessions = await repo.recent_sessions(1, "s-a", 8)
    assert [(x["session_id"], x["question"]) for x in sessions] == [("s-b", "Khách trả hàng thì sao?")]
    past = await repo.nearest_past_exchanges(1, vec(2), "s-a", 3, 0.5)
    assert [(p["question"], p["answer"]) for p in past] == [("Khách trả hàng thì sao?", "Lập hóa đơn điều chỉnh")]
    assert await repo.nearest_past_exchanges(1, vec(2), "s-b", 3, 0.5) == []  # another user's s-x never shows


async def test_v2_wrong_answers_are_not_offered_and_habits_replace_each_other(session_factory):
    from sqlalchemy import update as sql_update

    repo = SqlAlchemyMemoryRepository(session_factory)
    await _two_conversations(session_factory)
    async with session_factory() as s:
        await s.execute(sql_update(ChatMessage).where(ChatMessage.content == "Lập hóa đơn điều chỉnh")
                        .values(is_correct=False))
        await s.commit()
    past = await repo.nearest_past_exchanges(1, vec(2), None, 3, 0.5)
    assert past[0]["answer"] == ""
    await repo.replace_habits(1, [{"topic": "Chủ đề hay hỏi", "content": "Hay hỏi GTGT (2 lần, 2 cuộc trò chuyện)",
                                   "evidence": {"count": 2, "sessions": 2}}])
    await repo.replace_habits(1, [{"topic": "Chủ đề hay hỏi", "content": "Hay hỏi hóa đơn (3 lần, 2 cuộc trò chuyện)",
                                   "evidence": {"count": 3, "sessions": 2}}])
    habits = await repo.active(1, ("habit",))
    assert [(h["content"], h["topic"], h["evidence"]["count"]) for h in habits] == [
        ("Hay hỏi hóa đơn (3 lần, 2 cuộc trò chuyện)", "Chủ đề hay hỏi", 3)]
    await repo.set_message_embedding("00000000-0000-0000-0000-0000000000e2", vec(3))
    assert all(r["content"] != "Đáp quý 3" for r in await repo.unembedded_questions(10))


async def test_v2_a_temporary_chat_never_feeds_memory(session_factory):
    """Questions of a temporary chat (conversation_state memory_excluded) are left out of habits, recent
    conversations, history search and the embedding backfill."""
    from datetime import UTC, datetime

    repo = SqlAlchemyMemoryRepository(session_factory)
    await _two_conversations(session_factory)
    async with session_factory() as s:
        s.add(ChatSession(id="s-tmp", user_id=1, title="Tạm", status="active", company_context={}))
        await s.flush()
        s.add(ChatMessage(id="00000000-0000-0000-0000-0000000000f1", session_id="s-tmp", role="user",
                          content="Bí mật: sắp mở chi nhánh Đà Nẵng", created_at=datetime(2026, 11, 16, tzinfo=UTC),
                          conversation_state={"memory_excluded": True}, embedding=vec(2)))
        s.add(ChatMessage(id="00000000-0000-0000-0000-0000000000f2", session_id="s-tmp", role="user",
                          content="Câu tạm chưa có embedding", created_at=datetime(2026, 11, 16, 1, tzinfo=UTC),
                          conversation_state={"memory_excluded": True}))
        await s.commit()
    assert all("Đà Nẵng" not in q["content"] for q in await repo.recent_user_questions(1, 10))
    assert await repo.count_user_questions(1) == 2
    assert "s-tmp" not in [x["session_id"] for x in await repo.recent_sessions(1, None, 8)]
    assert all(p["session_id"] != "s-tmp" for p in await repo.nearest_past_exchanges(1, vec(2), None, 5, 0.5))
    assert all("tạm" not in r["content"] for r in await repo.unembedded_questions(10))



async def test_a_case_carries_the_passages_its_expert_cited(session_factory):
    """CASE_STORE_20261127: the agent reads the passages of the latest expert answer as sources, in their order."""
    from datetime import UTC, date, datetime, timedelta

    from app.infrastructure.persistence.models import ChatCitation, LegalChunk, LegalDocument

    t0 = datetime(2026, 11, 27, 1, 0, tzinfo=UTC)
    original, older, latest = (f"00000000-0000-0000-0000-0000000000{k}" for k in ("d1", "d2", "d3"))
    async with session_factory() as s:
        doc = LegalDocument(document_number="CASE-SRC", title="Luật mẫu", document_type="luat", minio_key="test/c",
                            status="active", effective_from=date(2020, 1, 1))
        s.add_all([doc, ChatSession(id="s-src", user_id=1, title="t", status="active", company_context={})])
        await s.flush()
        a, b, c = (LegalChunk(document_id=doc.id, structure_path=f"Điều {n}", content=f"Điều {n}.", token_count=5,
                              level="dieu", status="active", order_no=n) for n in (1, 2, 3))
        s.add_all([a, b, c])
        s.add(ChatMessage(id=original, session_id="s-src", role="assistant", content="sai", created_at=t0))
        await s.flush()
        for mid, at in ((older, t0 + timedelta(minutes=1)), (latest, t0 + timedelta(minutes=2))):
            s.add(ChatMessage(id=mid, session_id="s-src", role="expert", content="đúng", created_at=at,
                              reply_to_message_id=original))
        await s.flush()
        s.add_all([ChatCitation(message_id=older, chunk_id=a.id, quote="Điều 1.", order_no=0),
                   ChatCitation(message_id=latest, chunk_id=c.id, quote="Điều 3.", order_no=0),
                   ChatCitation(message_id=latest, chunk_id=b.id, quote="Điều 2.", order_no=1),
                   ChatCitation(message_id=latest, chunk_id=c.id, quote="Điều 3.", order_no=2)])
        await s.commit()
    repo = SqlAlchemyMemoryRepository(session_factory)
    await repo.add_case(original, "Hỏi?", "sai", "đúng", None, 9, vec(7))
    [found] = await repo.nearest_cases(vec(7), 2, 0.18)
    assert found["chunk_ids"] == [c.id, b.id]
    # a case whose expert answer cited nothing (or a case without its message) carries no passage
    mid = "00000000-0000-0000-0000-0000000000a1"
    async with session_factory() as s:
        s.add(ChatSession(id="s-case", user_id=1, title="t", status="active", company_context={}))
        await s.flush()
        s.add(ChatMessage(id=mid, session_id="s-case", role="assistant", content="sai"))
        await s.commit()
    await repo.add_case(mid, "Khác?", "sai", "đúng", None, 9, vec(8))
    assert (await repo.nearest_cases(vec(8), 2, 0.18))[0]["chunk_ids"] == []
