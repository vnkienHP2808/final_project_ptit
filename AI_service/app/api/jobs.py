from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.services.jobs import get_job_or_404, job_payload

router = APIRouter(prefix="/ai/jobs", tags=["jobs"])


@router.get("/{job_id}")
async def get_job(job_id: UUID, session: AsyncSession = Depends(get_session)) -> dict:
    return job_payload(await get_job_or_404(session, str(job_id)))
