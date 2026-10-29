"""SqlAlchemyIdempotencyStore against PostgreSQL: claim, replay, mismatch, expiry, stale takeover."""

from datetime import UTC, datetime, timedelta

import pytest

from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore

pytestmark = pytest.mark.integration
NOW = datetime(2026, 10, 28, 9, tzinfo=UTC)
TTL, STALE = timedelta(hours=24), timedelta(seconds=70)


async def claim(store, key="k", digest="h1", now=NOW):
    return await store.claim("7", key, digest, now, now + TTL, now - STALE)


async def test_claim_complete_replay_mismatch_and_expiry(session_factory) -> None:
    store = SqlAlchemyIdempotencyStore(session_factory)
    assert (await claim(store)).state == "new"
    assert (await claim(store)).state == "running"
    assert (await claim(store, digest="h2")).state == "mismatch"
    await store.complete("7", "k", "00000000-0000-0000-0000-000000000001", {"answer": "A"})
    done = await claim(store)
    assert done.state == "done" and done.response == {"answer": "A"}
    assert (await claim(store, now=NOW + TTL + timedelta(seconds=1))).state == "new"


async def test_release_and_stale_running_takeover(session_factory) -> None:
    store = SqlAlchemyIdempotencyStore(session_factory)
    assert (await claim(store, key="r")).state == "new"
    await store.release("7", "r")
    assert (await claim(store, key="r")).state == "new"
    assert (await claim(store, key="r", now=NOW + STALE + timedelta(seconds=1))).state == "new"
