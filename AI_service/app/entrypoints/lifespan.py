"""API lifespan: warm the shared local embedder and open outbound connections, without ingestion or inference."""

import asyncio
import logging
import time
from contextlib import asynccontextmanager

from sqlalchemy import text

from app.bootstrap import get_business_screen, get_conversation_screen, get_embedding_service, get_gateway
from app.config import get_settings
from app.infrastructure.persistence.database import get_session_factory

log = logging.getLogger(__name__)


async def warm_connections(settings) -> dict:
    """Best effort: on failure the first chat simply opens its own connections, as before."""

    async def timed(name, call):
        started = time.perf_counter()
        try:
            result = await asyncio.wait_for(call(), timeout=settings.connection_warmup_timeout_seconds)
        except Exception as exc:  # noqa: BLE001 - warmup must never block startup
            log.warning("%s connection warmup failed: %s", name, type(exc).__name__)
            result = type(exc).__name__
        return name, {"result": result, "ms": round((time.perf_counter() - started) * 1000)}

    async def database():
        async with get_session_factory()() as session:
            await session.execute(text("SELECT 1"))
        return "ok"

    return dict(await asyncio.gather(timed("llm", get_gateway().warm_connection), timed("database", database)))


@asynccontextmanager
async def lifespan(app):
    settings = get_settings()
    app.state.embedding_ready = False
    app.state.embedding_warmup_ms = None
    app.state.connection_warmup = None
    # Runs while the local model loads, so it adds nothing to startup time.
    warmup = asyncio.create_task(warm_connections(settings)) if settings.connection_warmup_on_startup else None
    try:
        if settings.embedding_provider == "local" and settings.embedding_warmup_on_startup:
            started = time.perf_counter()
            # Failure prevents accepting chat on a half-initialized local RAG process.
            await asyncio.wait_for(get_embedding_service().warmup(),
                                   timeout=settings.embedding_warmup_timeout_seconds)
            for screen in filter(None, (get_conversation_screen(), get_business_screen())):
                # The labelled examples, embedded once here instead of on the first question.
                await asyncio.wait_for(screen.vectors(), timeout=settings.embedding_warmup_timeout_seconds)
            app.state.embedding_warmup_ms = round((time.perf_counter() - started) * 1000)
            app.state.embedding_ready = True
        if warmup:
            app.state.connection_warmup = await warmup
    except BaseException:
        if warmup:
            warmup.cancel()
        raise
    yield
    app.state.embedding_ready = False
