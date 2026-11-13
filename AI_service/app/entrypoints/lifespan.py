"""API lifespan: warm the shared local embedder, without ingestion or remote inference."""

import asyncio
import time
from contextlib import asynccontextmanager

from app.bootstrap import get_conversation_screen, get_embedding_service
from app.config import get_settings


@asynccontextmanager
async def lifespan(app):
    settings = get_settings()
    app.state.embedding_ready = False
    app.state.embedding_warmup_ms = None
    if settings.embedding_provider == "local" and settings.embedding_warmup_on_startup:
        started = time.perf_counter()
        # Failure prevents accepting chat on a half-initialized local RAG process.
        await asyncio.wait_for(get_embedding_service().warmup(), timeout=settings.embedding_warmup_timeout_seconds)
        if screen := get_conversation_screen():
            # The labelled dialogue examples, embedded once here instead of on the first greeting.
            await asyncio.wait_for(screen.vectors(), timeout=settings.embedding_warmup_timeout_seconds)
        app.state.embedding_warmup_ms = round((time.perf_counter() - started) * 1000)
        app.state.embedding_ready = True
    yield
    app.state.embedding_ready = False
