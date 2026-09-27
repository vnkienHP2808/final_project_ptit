from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import JobCreated, TaxCheckRequest, TaxCheckResponse
from app.db import get_session
from app.graphs.tax_alert.graph import check_product
from app.redis_client import redis_dependency
from app.services.jobs import create_job

router = APIRouter(prefix="/ai", tags=["tax"])


@router.post("/tax/check", response_model=TaxCheckResponse)
async def tax_check(request: TaxCheckRequest) -> TaxCheckResponse:
    return TaxCheckResponse(**await check_product(request.product.model_dump()))


@router.post("/tax/scan", response_model=JobCreated)
async def scan_tax(
    payload: dict[str, object],
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(redis_dependency),
) -> JobCreated:
    # Luồng 2 is not implemented yet: the job is queued and the worker marks it
    # HANDLER_NOT_IMPLEMENTED, which is visible through GET /ai/jobs/{job_id}.
    job = await create_job(session, redis, "tax_scan", dict(payload))
    return JobCreated(job_id=job.id)


@router.get("/alerts")
async def list_alerts() -> dict[str, list[object]]:
    return {"items": []}


@router.post("/alerts/{alert_id}/feedback")
async def alert_feedback(alert_id: str, payload: dict[str, object]) -> dict[str, object]:
    return {"alert_id": alert_id, "status": "recorded", "feedback": payload}
