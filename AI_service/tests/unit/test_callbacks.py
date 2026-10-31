"""Callback envelope, signing and retry schedule (spec 6.2)."""

from types import SimpleNamespace

import httpx
import jwt

from app.config import Settings
from app.workers.callbacks import build_event, callback_token, deliver_event, job_event

SECRET = "unit-secret-0123456789abcdef0123456789"
CALLBACK_SECRET = "callback-secret-0123456789abcdef01234567"


def settings(**overrides) -> Settings:
    return Settings(_env_file=None, internal_jwt_secret=SECRET, spring_boot_callback_url="http://java/cb", **overrides)


def test_job_event_has_every_envelope_field():
    job = SimpleNamespace(id="j1", job_type="document_ingestion", status="done", result_summary={"a": 1},
                          errors=[], created_by=12, trace_id="t1")
    event = job_event(job)
    assert set(event) == {"event_id", "event_type", "job_id", "job_type", "status", "result", "errors",
                          "created_by", "trace_id", "occurred_at"}
    assert event["event_type"] == "job.finished" and event["occurred_at"].endswith("Z")
    assert build_event("x", {})["event_id"] != build_event("x", {})["event_id"]


def test_token_uses_callback_secret_when_set():
    token = callback_token(settings(callback_jwt_secret=CALLBACK_SECRET))
    claims = jwt.decode(token, CALLBACK_SECRET, algorithms=["HS256"], audience="spring-boot")
    assert claims["iss"] == "ai-service" and claims["sub"] == "ai-worker"
    assert claims["exp"] - claims["iat"] == 300
    jwt.decode(callback_token(settings()), SECRET, algorithms=["HS256"], audience="spring-boot")


async def test_retries_keep_event_id_resign_token_and_follow_the_schedule():
    seen, sleeps = [], []
    statuses = iter([500, 503, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(next(statuses))

    async def sleep(seconds):
        sleeps.append(seconds)

    event = build_event("job.finished", {"job_id": "j1"}, "t1")
    ok = await deliver_event(event, settings=settings(), sleep=sleep, transport=httpx.MockTransport(handler))
    assert ok is True and sleeps == [10, 20]
    bodies = [httpx.Response(200, content=r.content).json() for r in seen]
    assert {b["event_id"] for b in bodies} == {event["event_id"]}
    assert all(r.headers["X-Event-Id"] == event["event_id"] for r in seen)
    assert len(seen) == 3  # one request per attempt; fresh-JWT-per-attempt is asserted separately below


async def test_gives_up_after_six_retries():
    sleeps = []

    async def sleep(seconds):
        sleeps.append(seconds)

    transport = httpx.MockTransport(lambda request: httpx.Response(500))
    ok = await deliver_event(build_event("job.finished", {}), settings=settings(), sleep=sleep, transport=transport)
    assert ok is False and sleeps == [10, 20, 40, 80, 160, 300] and sum(sleeps) == 610


async def test_each_attempt_calls_callback_token(monkeypatch):
    import app.workers.callbacks as callbacks

    calls = []
    monkeypatch.setattr(callbacks, "callback_token", lambda s=None: calls.append(1) or "tok")
    statuses = iter([500, 200])
    transport = httpx.MockTransport(lambda request: httpx.Response(next(statuses)))

    async def sleep(seconds):
        return None

    await callbacks.deliver_event(build_event("x", {}), settings=settings(), sleep=sleep, transport=transport)
    assert len(calls) == 2


async def test_deliver_job_event_logs_and_swallows_delivery_errors(monkeypatch, caplog):
    import app.workers.consumer as consumer

    async def boom(event, **kwargs):
        raise RuntimeError("bad url")

    monkeypatch.setattr(consumer, "deliver_event", boom)
    with caplog.at_level("ERROR"):
        await consumer.deliver_job_event({"event_id": "e"}, "j1")
    assert "callback delivery for job j1 failed" in caplog.text


async def test_deliver_job_event_logs_and_swallows_session_errors(monkeypatch, caplog):
    import app.workers.consumer as consumer

    async def never(event, **kwargs):
        return False

    def broken_factory():
        raise RuntimeError("db down")

    monkeypatch.setattr(consumer, "deliver_event", never)
    monkeypatch.setattr(consumer, "get_session_factory", broken_factory)
    with caplog.at_level("ERROR"):
        await consumer.deliver_job_event({"event_id": "e"}, "j2")
    assert "callback delivery for job j2 failed" in caplog.text
