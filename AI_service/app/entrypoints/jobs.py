from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import Principal, allowed, require_internal_jwt, require_policy
from app.config import Settings, get_settings
from app.infrastructure.messaging.jobs import can_see, get_job_or_404, job_payload, list_jobs
from app.infrastructure.persistence.database import get_session
from app.shared.errors import NotFound

router = APIRouter(prefix="/ai/jobs", tags=["jobs"], dependencies=[Depends(require_policy("jobs"))])


@router.get("")
async def list_job_page(
    status: Literal["queued", "running", "done", "partial_failed", "failed"] | None = None,
    job_type: str | None = None,
    updated_after: datetime | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> dict:
    jobs = await list_jobs(
        session, owner=principal.user_ref, see_all=allowed(principal, "jobs_all", settings), status=status,
        job_type=job_type, updated_after=updated_after, offset=(page - 1) * size, limit=size,
    )
    return {"items": [job_payload(job) for job in jobs], "page": page, "size": size}


@router.get("/{job_id}")
async def get_job(
    job_id: UUID,
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> dict:
    job = await get_job_or_404(session, str(job_id))
    if not can_see(job, principal.user_ref, allowed(principal, "jobs_all", settings)):
        raise NotFound("Job not found")  # do not reveal other users' jobs
    return job_payload(job)
