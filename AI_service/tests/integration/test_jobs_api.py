"""Job ownership and reconciliation polling (spec 6.1)."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fakeredis import aioredis as fakeredis_aio

from app.auth import create_internal_token
from app.config import get_settings
from app.infrastructure.messaging.jobs import create_job
from app.infrastructure.messaging.redis import redis_dependency
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.models import AIJob
from app.main import app

pytestmark = pytest.mark.integration


@pytest.fixture
async def http(session_factory):
    redis = fakeredis_aio.FakeRedis(decode_responses=True)

    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[redis_dependency] = lambda: redis

    def client(sub: str, *roles: str) -> httpx.AsyncClient:
        token = create_internal_token(get_settings(), user_id=sub, roles=list(roles))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"})

    client.redis = redis
    yield client
    app.dependency_overrides.clear()


async def test_users_see_only_their_jobs_and_owner_sees_all(http, session_factory) -> None:
    async with session_factory() as session:
        mine = await create_job(session, http.redis, "tax_scan", {}, created_by=3)
        theirs = await create_job(session, http.redis, "document_ingestion", {}, created_by=4)
    async with http("3", "ACCOUNTANT") as accountant:
        listed = (await accountant.get("/ai/jobs")).json()["items"]
        assert [j["job_id"] for j in listed] == [mine.id]
        assert listed[0]["created_by"] == 3 and listed[0]["updated_at"]
        assert (await accountant.get(f"/ai/jobs/{theirs.id}")).status_code == 404
    async with http("1", "OWNER") as owner:
        assert {j["job_id"] for j in (await owner.get("/ai/jobs")).json()["items"]} >= {mine.id, theirs.id}


async def test_updated_after_filter_and_creator_from_jwt(http, session_factory) -> None:
    async with http("3", "ACCOUNTANT") as accountant:
        created = (await accountant.post("/ai/tax/scan", json={"scope": "full"})).json()
    async with session_factory() as session:
        job = await session.get(AIJob, created["job_id"])
        assert job.created_by == 3
        stamp = job.updated_at
    async with http("3", "ACCOUNTANT") as accountant:
        lo = (stamp - timedelta(seconds=1)).isoformat()
        hi = (stamp + timedelta(seconds=1)).isoformat()
        before = await accountant.get("/ai/jobs", params={"updated_after": lo})
        after = await accountant.get("/ai/jobs", params={"updated_after": hi})
    assert created["job_id"] in [j["job_id"] for j in before.json()["items"]]
    assert created["job_id"] not in [j["job_id"] for j in after.json()["items"]]
    assert datetime.fromisoformat(before.json()["items"][0]["updated_at"]).tzinfo is not None
    assert stamp <= datetime.now(UTC)


async def test_failed_delivery_appends_callback_failed(monkeypatch, http, session_factory) -> None:
    import app.workers.consumer as consumer

    async def never(event, **kwargs):
        return False

    monkeypatch.setattr(consumer, "deliver_event", never)
    monkeypatch.setattr(consumer, "get_session_factory", lambda: session_factory)
    async with session_factory() as session:
        job = await create_job(session, http.redis, "tax_scan", {}, created_by=3)
    await consumer.deliver_job_event(consumer.job_event(job), job.id)
    async with session_factory() as session:
        stored = await session.get(AIJob, job.id)
    assert stored.errors[-1]["code"] == "CALLBACK_FAILED" and stored.updated_at >= job.updated_at
