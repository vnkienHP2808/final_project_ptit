"""Sidebar, reviewer queue and review-by-JWT through HTTP on PostgreSQL; the QA workflow is a stub."""

from datetime import UTC, datetime, timedelta
from functools import partial

import httpx
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import get_settings
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.infrastructure.persistence.models import ChatMessage, ChatSession
from app.main import app
from app.modules.tax_qa.application.service import ChatService
from tests.conftest import add_idempotency_key

pytestmark = pytest.mark.integration
ASKER, OTHER, REVIEWER = 3, 4, 5


@pytest.fixture
async def http(session_factory):
    async def workflow(request, trace):
        return {"answer": "Cần chuyên gia.", "needs_expert": True, "confidence": 0.3, "intent": "tax_question",
                "trace_id": trace.trace_id, "status": "answered"}

    app.dependency_overrides[get_chat_service] = lambda: ChatService(
        partial(SqlAlchemyChatUnitOfWork, session_factory), workflow, 4
    )
    app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)

    def client(sub: int, *roles: str) -> httpx.AsyncClient:
        token = create_internal_token(get_settings(), user_id=str(sub), roles=list(roles))
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test",
            headers={"Authorization": f"Bearer {token}"}, event_hooks={"request": [add_idempotency_key]},
        )

    yield client
    app.dependency_overrides.clear()


async def test_sessions_list_only_shows_the_callers_sessions(http, session_factory) -> None:
    now = datetime.now(UTC)
    async with session_factory() as s:
        s.add_all([
            ChatSession(id="mine-old", user_id=ASKER, title="Cũ", status="active", company_context={},
                        updated_at=now - timedelta(hours=2)),
            ChatSession(id="mine-new", user_id=ASKER, title="Mới", status="active", company_context={},
                        updated_at=now),
            ChatSession(id="theirs", user_id=OTHER, title="Khác", status="active", company_context={}),
        ])
        await s.flush()  # no ORM relationship, so order the FK parent first
        s.add(ChatMessage(session_id="mine-new", role="user", content="  câu   hỏi " + "x" * 300))
        await s.commit()
    async with http(ASKER, "ACCOUNTANT") as client:
        response = await client.get("/ai/chat/sessions", params={"size": 10})
    assert response.status_code == 200, response.text  # not swallowed by /{session_id}
    items = response.json()["items"]
    assert [i["id"] for i in items] == ["mine-new", "mine-old"]
    assert items[0]["last_message_excerpt"].startswith("câu hỏi x") and len(items[0]["last_message_excerpt"]) == 200
    assert items[1]["last_message_excerpt"] is None


async def test_question_to_review_queue_to_approval_seen_by_the_asker(http) -> None:
    async with http(ASKER, "ACCOUNTANT") as asker:
        asked = await asker.post("/ai/chat", json={"session_id": "rq-1", "question": "Thuế TNDN của tôi?"})
        assert asked.status_code == 200, asked.text
        assert (await asker.get("/ai/chat/review-queue")).json()["code"] == "role_forbidden"
    message_id = asked.json()["message_id"]
    async with http(OTHER, "ACCOUNTANT") as other:
        assert (await other.get("/ai/chat/rq-1")).status_code == 403
    async with http(REVIEWER, "TAX_REVIEWER") as reviewer:
        queue = (await reviewer.get("/ai/chat/review-queue")).json()["items"]
        item = next(i for i in queue if i["message_id"] == message_id)
        assert item["question"] == "Thuế TNDN của tôi?" and item["asked_by"] == ASKER
        assert (await reviewer.get("/ai/chat/rq-1")).status_code == 200  # reviewer exception
        # An old client still sending reviewer_id must not choose who is recorded as the reviewer.
        reviewed = await reviewer.post(
            "/ai/chat/rq-1/expert-review", json={"message_id": message_id, "reviewer_id": 999, "approved": True}
        )
        assert reviewed.status_code == 200, reviewed.text
    async with http(ASKER, "ACCOUNTANT") as asker:
        history = (await asker.get("/ai/chat/rq-1")).json()["messages"]
    answer = next(m for m in history if m["message_id"] == message_id)
    assert answer["review_status"] == "approved"
    assert answer["reviewed_by"] == REVIEWER  # from JWT sub, body reviewer_id ignored
