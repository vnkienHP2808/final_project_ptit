"""Signed, at-least-once event delivery to Spring Boot (POST /internal/ai/callback, spec 6.2)."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import jwt

from app.config import Settings, get_settings

log = logging.getLogger(__name__)
CALLBACK_ISSUER = "ai-service"
CALLBACK_SUBJECT = "ai-worker"


def callback_token(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "iss": CALLBACK_ISSUER,
            "sub": CALLBACK_SUBJECT,
            "aud": settings.callback_jwt_audience,
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.callback_jwt_secret or settings.internal_jwt_secret,
        algorithm="HS256",
    )


def build_event(event_type: str, payload: dict, trace_id: str | None = None) -> dict:
    occurred_at = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {"event_id": str(uuid4()), "event_type": event_type, **payload, "trace_id": trace_id,
            "occurred_at": occurred_at}


def job_event(job) -> dict:
    return build_event(
        "job.finished",
        {
            "job_id": job.id,
            "job_type": job.job_type,
            "status": job.status,
            "result": job.result_summary or {},
            "errors": job.errors or [],
            "created_by": job.created_by,
        },
        job.trace_id,
    )


async def deliver_event(
    event: dict,
    *,
    settings: Settings | None = None,
    sleep=asyncio.sleep,
    transport: httpx.AsyncBaseTransport | None = None,
) -> bool:
    """POST the same event (same event_id) until a 2xx or the retry schedule runs out."""
    settings = settings or get_settings()
    delays = list(settings.callback_retry_delays)
    async with httpx.AsyncClient(timeout=10, transport=transport) as client:
        for attempt in range(len(delays) + 1):
            # A fresh token per attempt: the schedule (~10 minutes) outlives one 5-minute token.
            headers = {
                "Authorization": f"Bearer {callback_token(settings)}",
                "X-Trace-Id": event.get("trace_id") or "",
                "X-Event-Id": event["event_id"],
            }
            try:
                response = await client.post(settings.spring_boot_callback_url, json=event, headers=headers)
                response.raise_for_status()
                return True
            except httpx.HTTPError as exc:
                if attempt == len(delays):
                    log.warning("callback %s gave up after %d attempts: %s", event["event_id"], attempt + 1, exc)
                    return False
                await sleep(min(delays[attempt], 300))
    return False
