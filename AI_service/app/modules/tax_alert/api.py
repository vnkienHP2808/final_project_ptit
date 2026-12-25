from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, model_validator

from app.auth import Principal, require_internal_jwt, require_policy
from app.bootstrap import get_alert_store, get_job_queue, get_tax_scan_deps
from app.entrypoints.schemas import JobCreated, TaxCheckRequest, TaxCheckResponse
from app.modules.tax_alert.application.ports import AlertNotFound, AlertNotOpen
from app.modules.tax_alert.workflow import FeedbackRefused, answer_alert, check_product
from app.shared.errors import Conflict, InvalidInput, NotFound
from app.shared.ports import JobQueue

router = APIRouter(prefix="/ai", tags=["tax"], dependencies=[Depends(require_policy("tax"))])


class AlertFeedbackRequest(BaseModel):
    """The accountant's answer on an alert (spec 2026-11-19-tax-alert-scan §3.5)."""
    action: Literal["confirm", "dismiss", "override"]
    chosen_tax_category_id: int | None = Field(default=None, gt=0)
    reason: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def required_fields(self):
        if self.action == "dismiss" and not (self.reason or "").strip():
            raise ValueError("dismiss needs a reason")
        if self.action == "override" and self.chosen_tax_category_id is None:
            raise ValueError("override needs chosen_tax_category_id")
        return self


@router.post("/tax/check", response_model=TaxCheckResponse)
async def tax_check(request: TaxCheckRequest, deps=Depends(get_tax_scan_deps)) -> TaxCheckResponse:
    """Instant rule check of the product form (no model call); "pending" means the next scan decides."""
    return TaxCheckResponse(**await check_product(deps, request.product.model_dump()))


@router.post("/tax/scan", response_model=JobCreated)
async def scan_tax(
    payload: dict[str, object],
    principal: Principal = Depends(require_internal_jwt),
    queue: JobQueue = Depends(get_job_queue),
) -> JobCreated:
    # Luồng 2: the worker's tax_scan handler runs when TAX_ALERT_SCAN_ENABLED; otherwise the job fails with
    # HANDLER_NOT_IMPLEMENTED, visible through GET /ai/jobs/{job_id}.
    job_id = await queue.enqueue("tax_scan", dict(payload), created_by=principal.user_ref)
    return JobCreated(job_id=job_id)


@router.get("/alerts")
async def list_alerts(
    status: Literal["open", "confirmed", "dismissed", "overridden", "stale"] | None = "open",
    severity: Literal["high", "medium", "low"] | None = None,
    product_id: int | None = Query(default=None, gt=0),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    store=Depends(get_alert_store),
) -> dict[str, object]:
    items, total = await store.list_alerts(status, severity, product_id, (page - 1) * size, size)
    return {"items": items, "page": page, "size": size, "total": total}


@router.get("/alerts/{alert_id}")
async def get_alert(alert_id: UUID, store=Depends(get_alert_store)) -> dict[str, object]:
    try:
        return await store.get_alert(str(alert_id))
    except AlertNotFound:
        raise NotFound("Alert not found") from None


@router.post("/alerts/{alert_id}/feedback")
async def alert_feedback(
    alert_id: UUID,
    payload: AlertFeedbackRequest,
    principal: Principal = Depends(require_internal_jwt),
    deps=Depends(get_tax_scan_deps),
) -> dict[str, object]:
    """Records the answer and returns what Java applies to the ERP (`apply`); AI never writes the ERP database."""
    try:
        return await answer_alert(deps, str(alert_id), payload.action, payload.chosen_tax_category_id,
                                  payload.reason, principal.user_ref)
    except AlertNotFound:
        raise NotFound("Alert not found") from None
    except AlertNotOpen as exc:
        raise Conflict(f"Alert is already {exc.status}") from None
    except FeedbackRefused as exc:
        raise InvalidInput(str(exc), code=exc.code) from None
