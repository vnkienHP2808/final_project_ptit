"""Tải file lên một phiên chat (spec §2): chủ phiên, giới hạn 3 file và 30.000 ký tự, kiểm lại trong giao dịch ghi."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.config import Settings, get_settings
from app.modules.tax_qa.application.attachments import ChatFileService, ReadFile
from app.modules.tax_qa.domain.chat import ChatFileRecord, SessionRecord
from app.shared.errors import AccessDenied, InvalidInput, NotFound
from tests.unit.test_chat_application import FakeUnitOfWork
from tests.unit.test_chat_stream import REPLY, stream_app

FILE_ID = "00000000-0000-0000-0000-0000000000f1"


def record(i, chars=10):
    return ChatFileRecord(f"id-{i}", "s", 7, f"f{i}.pdf", "text", 1, chars, "x" * chars, datetime.now(UTC))


READ = ReadFile("text", 2, "Tổng 10.800.000")


def service(uows, read=READ, enabled=True):
    it = iter(uows)
    svc = ChatFileService(lambda: next(it), gateway=None, readers=None, vision=True, enabled=enabled)
    svc.read = AsyncMock(return_value=read)
    return svc


def uow(files, owner=7, added=None, session=True, deleted=True):
    chat = SessionRecord("s", owner, None, "active", {})
    return FakeUnitOfWork(SimpleNamespace(
        get_session=AsyncMock(return_value=chat if session else None),
        get_or_create_session=AsyncMock(return_value=chat),
        session_files=AsyncMock(return_value=files), add_file=AsyncMock(return_value=added or record(9, 15)),
        delete_file=AsyncMock(return_value=deleted)))


async def test_upload_reads_once_and_saves_the_text():
    first, second = uow([]), uow([])
    out = await service([first, second]).upload("s", 7, "hoa-don.pdf", b"%PDF")
    second.chat.add_file.assert_awaited_once_with("s", 7, "hoa-don.pdf", "text", 2, "Tổng 10.800.000")
    second.chat.get_or_create_session.assert_awaited_once_with("s", 7, {}, "")
    second.commit.assert_awaited_once()
    second.save_trace.assert_awaited_once()
    assert out["id"] == "id-9" and out["chars"] == 15 and "content" not in out


async def test_a_new_session_is_made_only_after_the_file_was_read():
    first, second = uow([], session=False), uow([])
    await service([first, second]).upload("s", 7, "a.pdf", b"x")
    first.chat.session_files.assert_not_awaited()
    second.chat.get_or_create_session.assert_awaited_once()


async def test_another_users_session_is_refused_before_reading():
    svc = service([uow([], owner=8)])
    with pytest.raises(AccessDenied):
        await svc.upload("s", 7, "a.pdf", b"x")
    svc.read.assert_not_awaited()


async def test_a_fourth_file_is_refused_before_reading():
    svc = service([uow([record(1), record(2), record(3)])])
    with pytest.raises(InvalidInput) as caught:
        await svc.upload("s", 7, "a.pdf", b"x")
    assert caught.value.code == "too_many_attachments"
    svc.read.assert_not_awaited()


async def test_text_over_the_conversation_total_is_refused_with_the_numbers():
    svc = service([uow([record(1, 24_000)]), uow([record(1, 24_000)])], read=ReadFile("text", 1, "y" * 7_000))
    with pytest.raises(InvalidInput) as caught:
        await svc.upload("s", 7, "a.pdf", b"x")
    assert caught.value.code == "attachments_too_long"
    assert "7.000" in str(caught.value) and "6.000" in str(caught.value) and "30.000" in str(caught.value)


async def test_upload_rechecks_room_inside_the_write_transaction():
    # Review Focus 1: another upload landed while this file was being read
    second = uow([record(1), record(2), record(3)])
    with pytest.raises(InvalidInput) as caught:
        await service([uow([]), second]).upload("s", 7, "a.pdf", b"x")
    assert caught.value.code == "too_many_attachments"
    second.chat.add_file.assert_not_awaited()
    second.commit.assert_not_awaited()


async def test_turned_off_refuses_with_422_code():
    with pytest.raises(InvalidInput) as caught:
        await service([], enabled=False).upload("s", 7, "a.pdf", b"x")
    assert caught.value.code == "attachments_disabled"


async def test_delete_checks_the_owner_and_reports_a_missing_file():
    gone = uow([], deleted=False)
    with pytest.raises(NotFound):
        await service([gone]).delete("s", "id-1", 7)
    gone.commit.assert_not_awaited()
    with pytest.raises(AccessDenied):
        await service([uow([], owner=8)]).delete("s", "id-1", 7)
    ok = uow([])
    await service([ok]).delete("s", "id-1", 7)
    ok.chat.delete_file.assert_awaited_once_with("s", "id-1")
    ok.commit.assert_awaited_once()


async def ask_with_files(**flags):
    seen = {}

    async def ask(*args, **kwargs):
        seen.update(kwargs)
        return REPLY

    app = stream_app(ask)
    settings = Settings(_env_file=None, **flags)
    app.dependency_overrides[get_settings] = lambda: settings
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        response = await client.post("/ai/chat", json={"session_id": "s", "question": "Q", "file_ids": [FILE_ID]},
                                     headers={"Idempotency-Key": "k1"})
    return response, seen

async def test_a_question_with_files_is_refused_while_the_feature_is_off():
    response, seen = await ask_with_files(chat_files_enabled=False, tax_qa_agent_answer_enabled=True)
    assert response.status_code == 422 and response.json()["code"] == "attachments_disabled"
    assert seen == {}
    response, _ = await ask_with_files(chat_files_enabled=True, tax_qa_agent_answer_enabled=False)
    assert response.status_code == 422 and response.json()["code"] == "attachments_disabled"


async def test_a_question_with_files_passes_their_ids_as_text():
    response, seen = await ask_with_files(chat_files_enabled=True, tax_qa_agent_answer_enabled=True)
    assert response.status_code == 200, response.text
    assert seen["file_ids"] == [FILE_ID]
