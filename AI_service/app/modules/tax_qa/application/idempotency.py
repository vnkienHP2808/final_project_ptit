"""Replay-safe chat submissions keyed by (principal, Idempotency-Key) (spec 4.1)."""

import hashlib
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

from app.shared.errors import Conflict, InvalidInput

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Claim:
    state: Literal["new", "done", "running", "mismatch"]
    response: dict | None = None


class IdempotencyStore(Protocol):
    async def claim(
        self, principal: str, key: str, request_hash: str, now: datetime, expires_at: datetime,
        stale_before: datetime,
    ) -> Claim: ...
    async def complete(self, principal: str, key: str, message_id: str | None, response: dict) -> None: ...
    async def release(self, principal: str, key: str) -> None: ...


def request_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


async def run_once(
    store: IdempotencyStore,
    principal: str,
    key: str,
    payload: dict,
    call: Callable[[], Awaitable[dict]],
    *,
    ttl: timedelta,
    running_timeout: timedelta,
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(UTC)
    claim = await store.claim(principal, key, request_hash(payload), now, now + ttl, now - running_timeout)
    if claim.state == "mismatch":
        raise InvalidInput("Idempotency-Key đã được dùng cho một nội dung khác.", code="idempotency_key_reused")
    if claim.state == "running":
        raise Conflict("Yêu cầu với Idempotency-Key này đang được xử lý.", code="request_in_progress")
    if claim.state == "done":
        return claim.response or {}
    try:
        response = await call()
    except BaseException:
        # Nothing was stored for the user, so the same key may be retried.
        try:
            await store.release(principal, key)
        except Exception:
            logger.exception("Could not release idempotency key %s", key)
        raise
    try:
        await store.complete(principal, key, response.get("message_id"), response)
    except Exception:
        # The answer is already produced and saved; do not turn it into a 500.
        logger.exception("Could not complete idempotency key %s", key)
    return response
