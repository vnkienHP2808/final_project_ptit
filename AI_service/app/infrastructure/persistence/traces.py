"""Map trace events to database rows."""

from app.shared.tracing import TraceContext


def trace_rows(trace: TraceContext) -> list:
    """ai_traces rows for every recorded event (added to a session by the caller)."""
    from app.infrastructure.persistence.models import AITrace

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
