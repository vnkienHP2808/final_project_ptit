"""Database-backed job lifecycle and Redis Streams publishing."""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException
from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.ai_tables import AIJob

JOB_TYPES = {"document_ingestion", "tax_scan", "forecast", "system_probe"}
TERMINAL = {"done", "partial_failed", "failed"}


def job_payload(job: AIJob) -> dict:
    return {
        "job_id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "progress": job.progress,
        "result_summary": job.result_summary or {},
        "errors": job.errors or [],
        "trace_id": job.trace_id,
        "created_at": job.created_at,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
    }


async def create_job(
    session: AsyncSession,
    redis: Redis,
    job_type: str,
    scope: dict,
    trace_id: str | None = None,
) -> AIJob:
    if job_type not in JOB_TYPES:
        raise ValueError(f"Unknown job type: {job_type}")
    job = AIJob(
        id=str(uuid4()),
        job_type=job_type,
        scope=scope,
        status="queued",
        progress=0,
        trace_id=trace_id or str(uuid4()),
    )
    session.add(job)
    await session.commit()
    try:
        await redis.xadd(get_settings().jobs_stream, {"job_id": job.id})
    except Exception as exc:
        job.status = "failed"
        job.errors = [{"code": "QUEUE_UNAVAILABLE", "message": "Redis Stream publish failed"}]
        job.finished_at = datetime.now(UTC)
        await session.commit()
        raise HTTPException(503, "Job queue unavailable") from exc
    return job


async def get_job_or_404(session: AsyncSession, job_id: str) -> AIJob:
    job = await session.scalar(select(AIJob).where(AIJob.id == job_id))
    if job is None:
        raise HTTPException(404, "Job not found")
    return job


async def claim_job(session: AsyncSession, job_id: str, stale_before: datetime | None = None) -> AIJob | None:
    conditions = [AIJob.id == job_id, AIJob.status == "queued"]
    if stale_before is not None:
        conditions = [
            AIJob.id == job_id,
            (AIJob.status == "queued") | ((AIJob.status == "running") & (AIJob.started_at < stale_before)),
        ]
    result = await session.execute(
        update(AIJob).where(*conditions).values(status="running", started_at=datetime.now(UTC)).returning(AIJob.id)
    )
    if result.scalar_one_or_none() is None:
        await session.rollback()
        return None
    await session.commit()
    return await session.scalar(select(AIJob).where(AIJob.id == job_id))


async def finish_job(
    session: AsyncSession,
    job: AIJob,
    status: str,
    result: dict | None = None,
    errors: list[dict] | None = None,
) -> None:
    if status not in TERMINAL:
        raise ValueError(f"Invalid terminal job status: {status}")
    job.status = status
    job.progress = 100
    job.result_summary = result or {}
    job.errors = errors or []
    job.finished_at = datetime.now(UTC)
    await session.commit()
