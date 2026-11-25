"""Progress reports for a streamed chat turn (plans 2026-11-13-chat-progress-stream, 2026-11-14-chat-thinking-steps).

Three kinds of report: a stage when a group of nodes starts, a step, one short line about what a node did (built by
code from its result, never the draft answer), and a delta, a piece of a reply the model is writing straight to the
reader (dialogue only, plan 2026-11-20-conversation-streaming). A listener is set for one request only; with none
set, reporting does nothing, so /ai/chat is unchanged.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

Listener = Callable[[str, dict], None]
_listener: ContextVar[Listener | None] = ContextVar("chat_progress_listener", default=None)
MAX_STEP_CHARS = 200


def active() -> bool:
    """Whether a streamed turn listens: describing a step costs nothing when nobody does."""
    return _listener.get() is not None


def report_stage(stage: str | None) -> None:
    listener = _listener.get()
    if stage is not None and listener is not None:
        listener("progress", {"stage": stage})


def report_step(text: str | None) -> None:
    listener = _listener.get()
    text = " ".join((text or "").split())
    if text and listener is not None:
        listener("step", {"text": text if len(text) <= MAX_STEP_CHARS else text[:MAX_STEP_CHARS - 1] + "…"})


def report_delta(text: str) -> None:
    listener = _listener.get()
    if text and listener is not None:
        listener("delta", {"text": text})


@contextmanager
def listening(listener: Listener) -> Iterator[None]:
    """Send this context's reports to listener(kind, data); tasks created inside copy the context and report too."""
    token = _listener.set(listener)
    try:
        yield
    finally:
        _listener.reset(token)
