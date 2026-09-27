from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import JobCreated
from app.db import get_session
from app.redis_client import redis_dependency
from app.services.jobs import create_job

router = APIRouter(prefix="/ai", tags=["forecast"])


@router.post("/forecast/run", response_model=JobCreated)
async def run_forecast(
    payload: dict[str, object],
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(redis_dependency),
) -> JobCreated:
    # Luồng 3 is not implemented yet: the job is queued and the worker marks it
    # HANDLER_NOT_IMPLEMENTED, which is visible through GET /ai/jobs/{job_id}.
    job = await create_job(session, redis, "forecast", dict(payload))
    return JobCreated(job_id=job.id)


@router.get("/forecast/{product_id}")
async def latest_forecast(product_id: int) -> dict[str, object]:
    return {"product_id": product_id, "forecast": None}


@router.get("/suggestions/restock")
async def restock_suggestions() -> dict[str, list[object]]:
    return {"items": []}


@router.get("/suggestions/pricing")
async def pricing_suggestions() -> dict[str, list[object]]:
    return {"items": []}
