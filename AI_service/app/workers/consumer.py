"""Redis Streams worker. Run with: python -m app.workers.consumer."""

import asyncio
import logging
import socket
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from redis.exceptions import ResponseError
from sqlalchemy import select

from app.config import get_settings
from app.infrastructure.messaging.jobs import claim_job, finish_job
from app.infrastructure.messaging.redis import blocking_redis
from app.infrastructure.persistence.database import get_session_factory
from app.infrastructure.persistence.models import AIJob
from app.shared.langsmith_tracing import flow_run
from app.workers.callbacks import deliver_event, job_event

logger = logging.getLogger(__name__)
READ_BLOCK_MS = 5000  # how long one XREADGROUP waits for a new job
JobHandler = Callable[[AIJob], Awaitable[dict]]


async def system_probe(job: AIJob) -> dict:
    return {"probe": "ok", "echo": (job.scope or {}).get("echo")}


async def document_ingestion(job: AIJob) -> dict:
    """Luồng 0 job: scope = {document_id, version_id, mode="stage"} (reviewer draft)
    or legacy {document_id, replaces[]} (publish mode; a legacy `metadata` key has no producer and is ignored)."""
    from app.bootstrap import get_ingestion_pipeline
    from app.infrastructure.persistence.traces import trace_rows
    from app.shared.tracing import TraceContext

    scope = job.scope or {}
    trace = TraceContext(trace_id=job.trace_id, flow="ingestion", job_id=job.id)
    try:
        pipeline = get_ingestion_pipeline()  # builds the gateway first, which turns LangSmith on when configured
        with flow_run(trace, "ingestion", {"document_id": scope.get("document_id"), "mode": scope.get("mode")}):
            if scope.get("mode") == "stage":
                return await pipeline.run(scope["document_id"], trace=trace, mode="stage",
                                          version_id=scope["version_id"])
            # Jobs queued before the legal admin (and CLI-style scopes) keep publish mode.
            return await pipeline.run(scope["document_id"], scope.get("replaces") or [], trace)
    finally:
        if trace.events:
            async with get_session_factory()() as session:
                session.add_all(trace_rows(trace))
                await session.commit()


async def tax_scan(job: AIJob) -> dict:
    """Luồng 2 job (spec 2026-11-19-tax-alert-scan): scope = {product_ids?, category_ids?, on_date?}."""
    from app.bootstrap import get_tax_scan_deps
    from app.infrastructure.persistence.traces import trace_rows
    from app.modules.tax_alert.workflow import run_scan
    from app.shared.tracing import TraceContext

    if not get_settings().tax_alert_scan_enabled:
        raise NotImplementedError("tax_scan is off (TAX_ALERT_SCAN_ENABLED=false)")
    trace = TraceContext(trace_id=job.trace_id, flow="tax_alert", job_id=job.id)
    try:
        deps = get_tax_scan_deps()
        with flow_run(trace, "tax_alert_scan", dict(job.scope or {})):
            return await run_scan(deps, job.scope or {}, job_id=job.id, trace=trace)
    finally:
        if trace.events:
            async with get_session_factory()() as session:
                session.add_all(trace_rows(trace))
                await session.commit()


HANDLERS: dict[str, JobHandler] = {"system_probe": system_probe, "document_ingestion": document_ingestion,
                                   "tax_scan": tax_scan}

_callback_tasks: set[asyncio.Task] = set()


async def deliver_job_event(event: dict, job_id: str) -> None:
    try:
        if await deliver_event(event):
            return
        async with get_session_factory()() as session:
            job = await session.get(AIJob, job_id)
            if job is not None:
                job.errors = [*(job.errors or []),
                              {"code": "CALLBACK_FAILED", "message": "Spring Boot callback failed after retries"}]
                job.updated_at = datetime.now(UTC)  # reconciliation polling picks the change up
                await session.commit()
    except Exception:
        logger.exception("callback delivery for job %s failed", job_id)


def _callback_done(task: asyncio.Task) -> None:
    _callback_tasks.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error("callback task crashed", exc_info=task.exception())


def schedule_callback(job: AIJob) -> asyncio.Task:
    """Deliver in the background so a slow or down backend never blocks the worker loop."""
    task = asyncio.create_task(deliver_job_event(job_event(job), job.id))
    _callback_tasks.add(task)
    task.add_done_callback(_callback_done)
    return task


def error_payload(exc: Exception) -> dict[str, str]:
    """Machine-readable job error. Only IngestionError carries a business code; provider errors
    also expose a `code` attribute (e.g. HTTP 401) that must not be mistaken for one."""
    from openai import OpenAIError

    from app.infrastructure.llm.gateway import LLMError
    from app.modules.ingestion.extract import IngestionError

    if isinstance(exc, IngestionError):
        return {"code": exc.code.upper(), "message": str(exc)}
    if isinstance(exc, LLMError):
        return {"code": "LLM_UNAVAILABLE", "message": str(exc)[:300]}
    if isinstance(exc, OpenAIError):
        return {"code": "PROVIDER_ERROR", "message": f"{type(exc).__name__}: {str(exc)[:300]}"}
    return {"code": "JOB_FAILED", "message": "Processing failed; see worker logs"}


async def process_job(job_id: str, *, reclaimed: bool = False) -> bool:
    """Return True when a message may be acknowledged."""
    async with get_session_factory()() as session:
        stale_before = None
        if reclaimed:
            stale_before = datetime.now(UTC) - timedelta(milliseconds=get_settings().job_claim_idle_ms)
        job = await claim_job(session, job_id, stale_before)
        if job is None:
            existing = await session.scalar(select(AIJob).where(AIJob.id == job_id))
            return existing is None or existing.status in {"done", "partial_failed", "failed"}
        try:
            handler = HANDLERS.get(job.job_type)
            if handler is None:
                raise NotImplementedError(f"No handler registered for {job.job_type}")
            result = await handler(job)
            # A handler that finished with per-item errors (tax_scan: a failed model batch) did not do all its work.
            partial = isinstance(result, dict) and bool(result.get("errors"))
            await finish_job(session, job, "partial_failed" if partial else "done", result)
        except NotImplementedError as exc:
            await session.rollback()
            job = await session.get(AIJob, job_id)
            await finish_job(session, job, "failed", errors=[{"code": "HANDLER_NOT_IMPLEMENTED", "message": str(exc)}])
        except Exception as exc:
            logger.exception("Job %s failed", job_id)
            await session.rollback()
            job = await session.get(AIJob, job_id)
            await finish_job(session, job, "failed", errors=[error_payload(exc)])
        schedule_callback(job)
        return True


async def handle_message(fields: dict, *, reclaimed: bool = False) -> bool:
    """Process one stream message; True means it may be acknowledged.

    Malformed messages are acknowledged (they can never succeed). Transient failures (database or Redis
    blips) are logged and left pending so the message is redelivered after `job_claim_idle_ms`.
    """
    job_id = fields.get("job_id")
    if not job_id:
        logger.error("dropping malformed job message: %r", fields)
        return True
    try:
        return await process_job(job_id, reclaimed=reclaimed)
    except Exception:
        logger.exception("transient failure while processing job %s; it will be retried", job_id)
        return False


async def consume_jobs() -> None:
    settings = get_settings()
    redis = blocking_redis(READ_BLOCK_MS)
    consumer = f"{socket.gethostname()}-{id(asyncio.current_task())}"
    try:
        await redis.xgroup_create(settings.jobs_stream, settings.consumer_group, id="0", mkstream=True)
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise
    logger.info("Job worker listening on %s (%s)", settings.jobs_stream, consumer)
    backoff = 1.0
    while True:
        try:
            await _poll_once(redis, settings, consumer)
            backoff = 1.0
        except Exception:
            logger.exception("worker loop error; retrying in %.0fs", backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)


async def _poll_once(redis, settings, consumer: str) -> None:
    _, abandoned, _ = await redis.xautoclaim(
        settings.jobs_stream,
        settings.consumer_group,
        consumer,
        min_idle_time=settings.job_claim_idle_ms,
        start_id="0-0",
        count=10,
    )
    for message_id, fields in abandoned:
        if await handle_message(fields, reclaimed=True):
            await redis.xack(settings.jobs_stream, settings.consumer_group, message_id)
    messages = await redis.xreadgroup(
        settings.consumer_group, consumer, {settings.jobs_stream: ">"}, count=10, block=READ_BLOCK_MS
    )
    for _, entries in messages:
        for message_id, fields in entries:
            if await handle_message(fields):
                await redis.xack(settings.jobs_stream, settings.consumer_group, message_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(consume_jobs())
