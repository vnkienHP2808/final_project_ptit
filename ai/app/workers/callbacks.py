import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import jwt

from app.config import get_settings


def callback_token() -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "iss": "ai-service",
            "sub": "ai-worker",
            "aud": settings.callback_jwt_audience,
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.internal_jwt_secret,
        algorithm="HS256",
    )


async def notify_backend(job_id: str, status: str, result: dict, trace_id: str) -> None:
    settings = get_settings()
    payload = {"job_id": job_id, "status": status, "result": result, "trace_id": trace_id}
    headers = {"Authorization": f"Bearer {callback_token()}", "X-Trace-Id": trace_id}
    async with httpx.AsyncClient(timeout=10) as client:
        for attempt in range(3):
            try:
                response = await client.post(settings.spring_boot_callback_url, json=payload, headers=headers)
                response.raise_for_status()
                return
            except httpx.HTTPError:
                if attempt == 2:
                    raise
                await asyncio.sleep(2**attempt)
