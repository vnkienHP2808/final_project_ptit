from fastapi import APIRouter, Depends

from app.auth import Principal, require_internal_jwt, require_policy
from app.bootstrap import get_job_queue
from app.entrypoints.schemas import JobCreated, TaxCheckRequest, TaxCheckResponse
from app.modules.tax_alert.workflow import check_product
from app.shared.ports import JobQueue

router = APIRouter(prefix="/ai", tags=["tax"], dependencies=[Depends(require_policy("tax"))])


@router.post("/tax/check", response_model=TaxCheckResponse)
async def tax_check(request: TaxCheckRequest) -> TaxCheckResponse:
    return TaxCheckResponse(**await check_product(request.product.model_dump()))


@router.post("/tax/scan", response_model=JobCreated)
async def scan_tax(
    payload: dict[str, object],
    principal: Principal = Depends(require_internal_jwt),
    queue: JobQueue = Depends(get_job_queue),
) -> JobCreated:
    # Luồng 2 is not implemented yet: the job is queued and the worker marks it
    # HANDLER_NOT_IMPLEMENTED, which is visible through GET /ai/jobs/{job_id}.
    job_id = await queue.enqueue("tax_scan", dict(payload), created_by=principal.user_ref)
    return JobCreated(job_id=job_id)


@router.get("/alerts")
async def list_alerts() -> dict[str, list[object]]:
    return {"items": []}


@router.post("/alerts/{alert_id}/feedback")
async def alert_feedback(alert_id: str, payload: dict[str, object]) -> dict[str, object]:
    return {"alert_id": alert_id, "status": "recorded", "feedback": payload}
