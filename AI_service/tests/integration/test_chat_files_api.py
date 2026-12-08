"""Tải file, gỡ file, lịch sử có files qua HTTP trên PostgreSQL; model đọc ảnh không được gọi (file chữ)."""

import asyncio
from functools import partial

import httpx
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_chat_file_service, get_chat_service
from app.config import get_settings
from app.infrastructure.persistence.chat_repository import SqlAlchemyChatRepository
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.main import app
from app.modules.product_import.files import upload_text
from app.modules.product_import.images import prepare_image, scanned_pages
from app.modules.tax_qa.application.attachments import ChatFileService, Readers
from app.modules.tax_qa.application.service import ChatService

pytestmark = pytest.mark.integration


@pytest.fixture
async def http(session_factory):
    uow = partial(SqlAlchemyChatUnitOfWork, session_factory)

    async def workflow(request, trace):  # never asked here: these tests only upload, list and delete
        raise AssertionError("no question in these tests")

    readers = Readers(upload_text, prepare_image, scanned_pages)
    app.dependency_overrides[get_chat_file_service] = lambda: ChatFileService(uow, None, readers, vision=False,
                                                                              enabled=True)
    app.dependency_overrides[get_chat_service] = lambda: ChatService(uow, workflow, 4)

    def client(sub: int) -> httpx.AsyncClient:
        token = create_internal_token(get_settings(), user_id=str(sub), roles=["ACCOUNTANT"])
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"})

    yield client
    app.dependency_overrides.clear()


async def test_upload_list_in_history_then_delete(http):
    async with http(3) as c:
        made = await c.post("/ai/chat/up-1/files", files={"file": ("ghi-chu.txt", "Hạn nộp 20/12/2026".encode())})
        assert made.status_code == 201, made.text
        body = made.json()
        assert body["name"] == "ghi-chu.txt" and body["kind"] == "text" and body["chars"] == 18
        assert body["pages"] is None and "content" not in body
        history = await c.get("/ai/chat/up-1")
        assert history.status_code == 200, history.text
        assert [f["id"] for f in history.json()["files"]] == [body["id"]]
        assert history.json()["messages"] == []
        assert (await c.get("/ai/chat/sessions")).json()["items"] == []  # no question yet: not in the list
        assert (await c.delete(f"/ai/chat/up-1/files/{body['id']}")).status_code == 204
        assert (await c.delete(f"/ai/chat/up-1/files/{body['id']}")).status_code == 404


async def test_another_user_cannot_upload_or_delete(http):
    async with http(3) as c:
        made = (await c.post("/ai/chat/up-2/files", files={"file": ("a.txt", b"abc")})).json()
    async with http(4) as other:
        assert (await other.post("/ai/chat/up-2/files", files={"file": ("b.txt", b"x")})).status_code == 403
        assert (await other.delete(f"/ai/chat/up-2/files/{made['id']}")).status_code == 403
        assert (await other.get("/ai/chat/up-2")).status_code == 403


async def test_unsupported_file_is_422_with_its_code(http):
    async with http(3) as c:
        response = await c.post("/ai/chat/up-3/files", files={"file": ("a.doc", b"x")})
    assert response.status_code == 422 and response.json()["code"] == "unsupported_file"
    assert ".docx" in response.json()["detail"]


@pytest.fixture
def slow_writes(monkeypatch):
    """Keep every transaction open a moment after it looked, so two uploads sent together really overlap."""
    listed, made = SqlAlchemyChatRepository.session_files, SqlAlchemyChatRepository.get_or_create_session

    async def session_files(self, *args, **kwargs):
        files = await listed(self, *args, **kwargs)
        await asyncio.sleep(0.3)
        return files

    async def get_or_create_session(self, *args, **kwargs):
        chat = await made(self, *args, **kwargs)
        await asyncio.sleep(0.3)
        return chat

    monkeypatch.setattr(SqlAlchemyChatRepository, "session_files", session_files)
    monkeypatch.setattr(SqlAlchemyChatRepository, "get_or_create_session", get_or_create_session)


async def test_two_uploads_at_once_cannot_pass_the_three_file_limit(http, slow_writes):
    async with http(3) as c:
        for name in ("a.txt", "b.txt"):
            assert (await c.post("/ai/chat/up-4/files", files={"file": (name, b"abc")})).status_code == 201
        both = await asyncio.gather(*(c.post("/ai/chat/up-4/files", files={"file": (name, b"abc")})
                                      for name in ("c.txt", "d.txt")))
        assert sorted(r.status_code for r in both) == [201, 422]
        assert next(r for r in both if r.status_code == 422).json()["code"] == "too_many_attachments"
        assert len((await c.get("/ai/chat/up-4")).json()["files"]) == 3


async def test_two_first_uploads_at_once_share_the_new_session(http, slow_writes):
    # one tab can do this: the second file is picked while the first is still being read
    async with http(3) as c:
        both = await asyncio.gather(*(c.post("/ai/chat/up-5/files", files={"file": (name, b"abc")})
                                      for name in ("a.txt", "b.txt")))
        assert [r.status_code for r in both] == [201, 201]
        assert {f["name"] for f in (await c.get("/ai/chat/up-5")).json()["files"]} == {"a.txt", "b.txt"}
