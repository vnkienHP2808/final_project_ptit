from fastapi import APIRouter, Depends

from app.auth import Principal, require_internal_jwt, require_policy
from app.bootstrap import get_job_queue
from app.entrypoints.schemas import JobCreated
from app.shared.ports import JobQueue

router = APIRouter(prefix="/ai", tags=["forecast"], dependencies=[Depends(require_policy("forecast"))])


@router.post("/forecast/run", response_model=JobCreated)
async def run_forecast(
    payload: dict[str, object],
    principal: Principal = Depends(require_internal_jwt),
    queue: JobQueue = Depends(get_job_queue),
) -> JobCreated:
    # Luồng 3 is not implemented yet: the job is queued and the worker marks it
    # HANDLER_NOT_IMPLEMENTED, which is visible through GET /ai/jobs/{job_id}.
    job_id = await queue.enqueue("forecast", dict(payload), created_by=principal.user_ref)
    return JobCreated(job_id=job_id)


@router.get("/forecast/{product_id}")
async def latest_forecast(product_id: int) -> dict[str, object]:
    return {"product_id": product_id, "forecast": None}


@router.get("/suggestions/restock")
async def restock_suggestions() -> dict[str, list[object]]:
    return {"items": []}


@router.get("/suggestions/pricing")
async def pricing_suggestions() -> dict[str, list[object]]:
    return {"items": []}
