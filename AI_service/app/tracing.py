"""Per-run tracing: every node/LLM call becomes one TraceEvent; persisted to ai_traces at the flow boundary."""

import time
from dataclasses import dataclass, field
from uuid import uuid4

EXCERPT_CHARS = 500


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


def trace_rows(trace: TraceContext) -> list:
    """ai_traces rows for every recorded event (added to a session by the caller)."""
    from app.models.ai_tables import AITrace

    return [
        AITrace(
            trace_id=trace.trace_id,
            flow=trace.flow,
            job_id=trace.job_id,
            session_id=trace.session_id,
            node_name=e.node_name,
            model_name=e.model_name,
            prompt_version=e.prompt_version,
            input_tokens=e.input_tokens,
            output_tokens=e.output_tokens,
            estimated_cost=e.estimated_cost,
            duration_ms=e.duration_ms,
            used_fallback=e.used_fallback,
            input_excerpt=e.input_excerpt,
            output_excerpt=e.output_excerpt,
        )
        for e in trace.events
    ]
