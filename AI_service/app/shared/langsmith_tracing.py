"""Optional LangSmith tracing, off unless LANGSMITH_TRACING=true and LANGSMITH_API_KEY is set.

ai_traces stays the record of tokens, cost and fallbacks; LangSmith adds the tree view of one run. Each flow
(tax_qa, ingestion, tax_alert, web lookup) opens one root run here, and the LangGraph nodes and every chat completion
of the gateway's wrapped client nest under it. The root carries the ai_traces trace_id, so a run in LangSmith and
its rows in ai_traces can be matched.

Tracing sends prompts, retrieved passages, company context and answers to LangSmith's servers; the hide settings
send the run tree without them. Images (data URLs) are never sent, even when inputs are not hidden. Nothing here may
fail a flow: a LangSmith problem is logged and the flow runs untraced.
"""

import logging
import re
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

log = logging.getLogger(__name__)

_client: Any = None  # langsmith.Client once a gateway with tracing enabled is built
_project: str | None = None

IMAGE_DATA_URL = re.compile(r"^data:image/[\w.+-]+;base64,", re.IGNORECASE)


def without_images(inputs: dict) -> dict:
    """A copy of a run's inputs with every image data URL replaced by a note of its size, so a shop's product-list
    photos (product import, phase 4) never leave the server when LangSmith runs with inputs shown. The inputs passed
    in are not changed."""

    def walk(value: Any) -> Any:
        if isinstance(value, str) and IMAGE_DATA_URL.match(value):
            return f"[ảnh không gửi lên LangSmith, {len(value)} ký tự]"
        if isinstance(value, dict):
            return {key: walk(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [walk(item) for item in value]
        return value

    return walk(inputs)


def activate(api_key: str, project: str, endpoint: str | None = None, *,
             hide_inputs: bool = False, hide_outputs: bool = False) -> Any:
    """Create the LangSmith client the flow runs report to. Called by the LLM gateway when tracing is enabled."""
    global _client, _project
    from langsmith import Client

    _client = Client(api_key=api_key, api_url=endpoint or None,
                     hide_inputs=True if hide_inputs else without_images, hide_outputs=hide_outputs)
    _project = project
    return _client


def deactivate() -> None:
    """Send what is queued and stop tracing (shutdown and tests)."""
    global _client, _project
    flush()
    _client, _project = None, None


def is_active() -> bool:
    return _client is not None


def flush() -> None:
    if _client is None:
        return
    try:
        _client.flush()
    except Exception as exc:  # noqa: BLE001 - tracing must never fail the caller
        log.warning("LangSmith flush failed: %s", exc)


@contextmanager
def flow_run(trace: Any, name: str, inputs: dict[str, Any] | None = None) -> Iterator[None]:
    """One root run for a flow; a no-op while tracing is off. `trace` is the flow's TraceContext."""
    stack = ExitStack()
    if _client is not None:
        try:
            import langsmith as ls

            metadata = {key: value for key, value in {
                "trace_id": trace.trace_id, "flow": trace.flow, "session_id": trace.session_id,
                "job_id": trace.job_id}.items() if value}
            stack.enter_context(ls.tracing_context(enabled=True, client=_client, project_name=_project))
            stack.enter_context(ls.trace(name, run_type="chain", inputs=inputs or {}, metadata=metadata,
                                         tags=[trace.flow] if trace.flow else [], client=_client,
                                         project_name=_project))
        except Exception as exc:  # noqa: BLE001 - tracing must never fail the caller
            log.warning("LangSmith run %s not started: %s", name, exc)
            stack.close()
            stack = ExitStack()
    with stack:
        yield
