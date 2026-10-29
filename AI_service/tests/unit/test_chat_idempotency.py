"""Spec 4.1: the same Idempotency-Key never runs the pipeline twice."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from app.auth import Principal, require_internal_jwt
from app.bootstrap import get_chat_service, get_idempotency_store
from app.entrypoints.errors import install_error_handlers
from app.modules.tax_qa.api import router
from app.modules.tax_qa.application.idempotency import request_hash, run_once
from app.shared.errors import Conflict, InvalidInput, ServiceUnavailable
from tests.conftest import FakeIdempotencyStore

TTL, RUNNING = timedelta(hours=24), timedelta(seconds=70)
NOW = datetime(2026, 10, 28, tzinfo=UTC)


async def test_done_key_returns_stored_response_without_calling_again():
    store, call = FakeIdempotencyStore(), AsyncMock(return_value={"message_id": "m1", "answer": "A"})
    first = await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    second = await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert first == second == {"message_id": "m1", "answer": "A"}
    call.assert_awaited_once()


async def test_running_key_conflicts_and_changed_body_is_rejected():
    store = FakeIdempotencyStore()
    await store.claim("7", "k", request_hash({"q": 1}), NOW, NOW + TTL, NOW - RUNNING)
    with pytest.raises(Conflict) as running:
        await run_once(store, "7", "k", {"q": 1}, AsyncMock(), ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert running.value.code == "request_in_progress"
    with pytest.raises(InvalidInput) as reused:
        await run_once(store, "7", "k", {"q": 2}, AsyncMock(), ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert reused.value.code == "idempotency_key_reused"


async def test_failed_attempt_releases_the_key_so_the_same_key_can_retry():
    store = FakeIdempotencyStore()
    with pytest.raises(ServiceUnavailable):
        await run_once(store, "7", "k", {"q": 1}, AsyncMock(side_effect=ServiceUnavailable("erp")),
                       ttl=TTL, running_timeout=RUNNING, now=NOW)
    retry = AsyncMock(return_value={"message_id": "m2"})
    assert (await run_once(store, "7", "k", {"q": 1}, retry, ttl=TTL, running_timeout=RUNNING, now=NOW))[
        "message_id"
    ] == "m2"


async def test_keys_are_scoped_per_principal_and_expire():
    store = FakeIdempotencyStore()
    call = AsyncMock(side_effect=[{"message_id": "a"}, {"message_id": "b"}, {"message_id": "c"}])
    await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    await run_once(store, "8", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    later = NOW + TTL + timedelta(seconds=1)
    assert (await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=later))[
        "message_id"
    ] == "c"


def chat_app(principal: Principal, store: FakeIdempotencyStore, ask: AsyncMock) -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[require_internal_jwt] = lambda: principal
    app.dependency_overrides[get_chat_service] = lambda: SimpleNamespace(ask=ask)
    app.dependency_overrides[get_idempotency_store] = lambda: store
    return app


REPLY = {"session_id": "s", "message_id": "00000000-0000-0000-0000-000000000001", "answer": "A",
         "confidence": 0.9, "needs_expert": False, "intent": "tax_question", "trace_id": "t"}


async def post(app: FastAPI, headers: dict) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.post("/ai/chat", json={"session_id": "s", "question": "Q"}, headers=headers)


async def test_user_must_send_idempotency_key_and_a_replay_does_not_ask_twice():
    ask = AsyncMock(return_value=REPLY)
    app = chat_app(Principal("7"), FakeIdempotencyStore(), ask)
    missing = await post(app, {})
    assert missing.status_code == 422 and missing.json()["code"] == "invalid_input"
    first = await post(app, {"Idempotency-Key": "k1"})
    second = await post(app, {"Idempotency-Key": "k1"})
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    ask.assert_awaited_once()


async def test_service_principal_may_omit_the_key():
    ask = AsyncMock(return_value=REPLY)
    assert (await post(chat_app(Principal("ai-test-ui"), FakeIdempotencyStore(), ask), {})).status_code == 200


class BrokenComplete(FakeIdempotencyStore):
    async def complete(self, principal, key, message_id, response):
        raise RuntimeError("db down")


class BrokenRelease(FakeIdempotencyStore):
    async def release(self, principal, key):
        raise RuntimeError("db down")


async def test_complete_failure_is_logged_and_the_produced_answer_is_still_returned(caplog):
    call = AsyncMock(return_value={"message_id": "m1", "answer": "A"})
    result = await run_once(BrokenComplete(), "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert result == {"message_id": "m1", "answer": "A"}
    assert "Could not complete idempotency key" in caplog.text


async def test_release_failure_never_masks_the_original_error(caplog):
    with pytest.raises(ServiceUnavailable):
        await run_once(BrokenRelease(), "7", "k", {"q": 1}, AsyncMock(side_effect=ServiceUnavailable("erp")),
                       ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert "Could not release idempotency key" in caplog.text
