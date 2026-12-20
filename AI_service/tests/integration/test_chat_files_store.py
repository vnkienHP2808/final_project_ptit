"""Bảng chat_files (spec 2026-11-30-chat-file-attachments §2.2): lưu chữ đọc ra, xóa phiên thì xóa theo."""

import pytest
from sqlalchemy import func, select

from app.infrastructure.persistence.chat_repository import SqlAlchemyChatRepository
from app.infrastructure.persistence.models import ChatFile, ChatSession

pytestmark = pytest.mark.integration


async def test_files_are_kept_per_session_in_order_and_go_with_the_session(session_factory):
    async with session_factory() as s:
        repo = SqlAlchemyChatRepository(s)
        await repo.get_or_create_session("f-1", 3, {}, "")
        a = await repo.add_file("f-1", 3, "hoa-don.pdf", "text", 1, "Tổng cộng 10.800.000")
        b = await repo.add_file("f-1", 3, "bang-ke.xlsx", "sheet", 2, "A | B")
        await s.commit()
    async with session_factory() as s:
        repo = SqlAlchemyChatRepository(s)
        files = await repo.session_files("f-1")
        assert [f.name for f in files] == ["hoa-don.pdf", "bang-ke.xlsx"]
        assert files[0].chars == len("Tổng cộng 10.800.000") and files[0].user_id == 3
        assert [f.id for f in await repo.session_files("f-1", [b.id])] == [b.id]
        assert await repo.session_files("other", [a.id]) == []
        assert await repo.delete_file("f-1", a.id) is True
        assert await repo.delete_file("f-1", a.id) is False
        await s.commit()
    async with session_factory() as s:
        await s.delete(await s.get(ChatSession, "f-1"))
        await s.commit()
        assert await s.scalar(select(func.count()).select_from(ChatFile)) == 0


async def test_session_made_by_an_upload_has_no_title_until_the_first_question(session_factory):
    async with session_factory() as s:
        repo = SqlAlchemyChatRepository(s)
        made = await repo.get_or_create_session("f-2", 3, {}, "")
        assert made.title is None
        assert [r["id"] for r in await repo.list_sessions(3, 0, 10)] == []
        named = await repo.get_or_create_session("f-2", 3, {}, "  Hóa đơn này   đúng chưa? ")
        assert named.title == "Hóa đơn này đúng chưa?"
        assert [r["id"] for r in await repo.list_sessions(3, 0, 10)] == ["f-2"]


async def test_user_message_keeps_the_files_it_used(session_factory):
    async with session_factory() as s:
        repo = SqlAlchemyChatRepository(s)
        await repo.get_or_create_session("f-3", 3, {}, "Câu hỏi")
        await repo.save_exchange("f-3", "Câu hỏi", {"answer": "Trả lời", "_user_files": [{"id": "x", "name": "a.pdf"}]})
        await s.commit()
        messages = await repo.messages_with_citations("f-3")
    assert messages[0]["role"] == "user" and messages[0]["files"] == [{"id": "x", "name": "a.pdf"}]
    assert "files" not in messages[1]
