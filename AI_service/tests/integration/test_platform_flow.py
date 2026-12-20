"""What the Java proxy will do, end to end, with sample role JWTs; no paid model calls."""

from functools import partial

import httpx
import pytest
from fakeredis import aioredis as fakeredis_aio

import app.workers.consumer as consumer
from app.auth import create_internal_token
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import get_settings
from app.infrastructure.messaging.redis import redis_dependency
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.main import app
from app.modules.tax_qa.application.service import ChatService

pytestmark = pytest.mark.integration
KETOAN01, TRUONG_LUAT, NHANKIEN = 3, 5, 1


@pytest.fixture
async def platform(session_factory, monkeypatch):
    calls = {"workflow": 0}
    events = []
    redis = fakeredis_aio.FakeRedis(decode_responses=True)

    async def workflow(request, trace):
        calls["workflow"] += 1
        return {"answer": "Cần chuyên gia xác nhận.", "needs_expert": True, "confidence": 0.4,
                "intent": "tax_question", "trace_id": trace.trace_id, "status": "answered"}

    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_chat_service] = lambda: ChatService(
        partial(SqlAlchemyChatUnitOfWork, session_factory), workflow, 4
    )
    app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)
    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[redis_dependency] = lambda: redis
    monkeypatch.setattr(consumer, "get_session_factory", lambda: session_factory)
    # .env gốc bật TAX_ALERT_SCAN_ENABLED: job quét thuế chạy thật qua DB dev (không có job của test), vướng khóa ngoại
    # tax_alerts_job_id_fkey. Worker dùng bản sao cấu hình có cờ tắt; các giá trị khác (tên stream, nhóm) giữ nguyên
    worker_settings = get_settings().model_copy(update={"tax_alert_scan_enabled": False})
    monkeypatch.setattr(consumer, "get_settings", lambda: worker_settings)
    monkeypatch.setattr(consumer, "schedule_callback", lambda job: events.append(consumer.job_event(job)))

    def as_user(sub: int, *roles: str) -> httpx.AsyncClient:
        token = create_internal_token(get_settings(), user_id=str(sub), roles=list(roles))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"})

    yield as_user, calls, events
    app.dependency_overrides.clear()


async def test_java_proxy_flow(platform) -> None:
    as_user, calls, events = platform
    body = {"session_id": "sim-1", "question": "Doanh nghiệp tôi nộp TNDN bao nhiêu?"}
    async with as_user(KETOAN01, "ACCOUNTANT") as ketoan:
        first = await ketoan.post("/ai/chat", json=body, headers={"Idempotency-Key": "send-1"})
        replay = await ketoan.post("/ai/chat", json=body, headers={"Idempotency-Key": "send-1"})
        assert first.status_code == replay.status_code == 200 and first.json() == replay.json()
        assert calls["workflow"] == 1  # Idempotency: no second pipeline run, no second charge
        assert [s["id"] for s in (await ketoan.get("/ai/chat/sessions")).json()["items"]] == ["sim-1"]
        assert (await ketoan.get("/ai/admin/usage")).status_code == 403
        job = (await ketoan.post("/ai/tax/scan", json={"scope": "full"})).json()
    async with as_user(TRUONG_LUAT, "TAX_REVIEWER") as reviewer:
        queue = (await reviewer.get("/ai/chat/review-queue")).json()["items"]
        assert any(i["message_id"] == first.json()["message_id"] for i in queue)
        approved = await reviewer.post(
            "/ai/chat/sim-1/expert-review", json={"message_id": first.json()["message_id"], "approved": True}
        )
        assert approved.status_code == 200, approved.text
        assert (await reviewer.get(f"/ai/jobs/{job['job_id']}")).status_code == 404
    assert await consumer.process_job(job["job_id"]) is True
    assert events and events[0]["job_id"] == job["job_id"] and events[0]["created_by"] == KETOAN01
    assert events[0]["status"] == "failed" and events[0]["errors"][0]["code"] == "HANDLER_NOT_IMPLEMENTED"
    async with as_user(NHANKIEN, "OWNER") as owner:
        assert (await owner.get("/ai/admin/usage")).status_code == 200
        assert job["job_id"] in [j["job_id"] for j in (await owner.get("/ai/jobs")).json()["items"]]
