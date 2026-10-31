from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from app.config import get_settings
from app.infrastructure.persistence.models import ChatSession
from app.main import app as backend
from app.modules.tax_qa.workflows.schemas import ConversationResult
from deploy.public_gateway import PublicSettings, create_app
from tests.integration.test_jev_chat_api import jev_chat as mock_chat_fixture

jev_chat = mock_chat_fixture
pytestmark = pytest.mark.integration


async def test_anonymous_browsers_cannot_read_write_or_rate_each_others_sessions(jev_chat, session_factory, tmp_path):
    jev_chat.provider.intent = "conversation"
    jev_chat.gateway.set("conversation", ConversationResult(route="reply", answer="Synthetic model reply"))
    settings = PublicSettings(
        origin="https://chat.test",
        internal_secret=get_settings().internal_jwt_secret,
        cookie_secret="separate-anonymous-browser-test-key-with-32-bytes",
        limits_db=str(tmp_path / "limits.db"),
        static_dir=str(tmp_path),
    )
    gateway = create_app(settings, transport=httpx.ASGITransport(app=backend))
    async with (
        httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway), base_url=settings.origin) as a,
        httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway), base_url=settings.origin) as b,
    ):
        for browser in [a, b]:
            assert (await browser.get("/dev-api/config")).status_code == 200
        sid = f"ui-test-{uuid4()}"
        result = await a.post("/dev-api/live/ai/chat", json={"session_id": sid, "question": "Hello"})
        assert result.status_code == 200
        answer = result.json()
        assert answer["answer"] == "Synthetic model reply" and answer["intent"] == "conversation"
        assert (await a.get(f"/dev-api/live/ai/chat/{sid}")).status_code == 200
        assert (await b.get(f"/dev-api/live/ai/chat/{sid}")).status_code == 403
        assert (
            await b.post("/dev-api/live/ai/chat", json={"session_id": sid, "question": "Hijack"})
        ).status_code == 403
        assert (
            await b.post(
                f"/dev-api/live/ai/chat/{sid}/messages/{answer['message_id']}/feedback", json={"is_correct": False}
            )
        ).status_code == 403
        second = await b.post("/dev-api/live/ai/chat", json={"session_id": f"ui-test-{uuid4()}", "question": "Hello"})
        assert second.status_code == 200
    async with session_factory() as db:
        rows = list(await db.scalars(select(ChatSession)))
        assert len(rows) == 2 and all(r.user_id is not None for r in rows)
        assert rows[0].user_id != rows[1].user_id
    assert len(jev_chat.provider.calls) == 2
