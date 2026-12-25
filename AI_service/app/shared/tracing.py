"""Per-run tracing: every node/LLM call becomes one TraceEvent; persisted to ai_traces at the flow boundary."""

import asyncio
import logging
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from uuid import uuid4

EXCERPT_CHARS = 500
log = logging.getLogger(__name__)
_active_trace: ContextVar["TraceContext | None"] = ContextVar("active_qa_trace", default=None)


@contextmanager
def trace_scope(trace: "TraceContext"):
    token = _active_trace.set(trace)
    try:
        yield
    finally:
        _active_trace.reset(token)


@contextmanager
def timed_phase(name: str, *, model_name: str | None = None):
    """Record elapsed wall time even when a deadline cancels an in-flight phase."""
    started, outcome = time.perf_counter(), "completed"
    try:
        yield
    except asyncio.CancelledError:
        outcome = "cancelled"
        raise
    except Exception:
        outcome = "error"
        raise
    finally:
        trace = _active_trace.get()
        if trace is not None:
            trace.record(name, started, model_name=model_name, output_excerpt=outcome)
        log.info(
            "phase=%s duration_ms=%d outcome=%s trace_id=%s",
            name,
            round((time.perf_counter() - started) * 1000),
            outcome,
            trace.trace_id if trace else "startup",
        )


def excerpt(value: object, limit: int = EXCERPT_CHARS) -> str | None:
    if value is None:
        return None
    text = value if isinstance(value, str) else str(value)
    return text if len(text) <= limit else text[:limit] + "…"


@dataclass(slots=True)
class TraceEvent:
    node_name: str
    duration_ms: int
    model_name: str | None = None
    prompt_version: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost: float = 0.0
    used_fallback: bool = False
    input_excerpt: str | None = None
    output_excerpt: str | None = None
    cost_known: bool = True  # token usage alone is not a billing amount


@dataclass
class TraceContext:
    trace_id: str = field(default_factory=lambda: str(uuid4()))
    flow: str | None = None
    session_id: str | None = None
    job_id: str | None = None
    events: list[TraceEvent] = field(default_factory=list)

    def record(self, node_name: str, started_at: float, **metadata: object) -> TraceEvent:
        event = TraceEvent(
            node_name=node_name,
            duration_ms=round((time.perf_counter() - started_at) * 1000),
            **metadata,  # type: ignore[arg-type]
        )
        self.events.append(event)
        return event

    @property
    def total_tokens(self) -> tuple[int, int]:
        return sum(e.input_tokens for e in self.events), sum(e.output_tokens for e in self.events)
