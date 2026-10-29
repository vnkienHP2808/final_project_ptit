"""legal.corpus_changed (legal admin spec 6.2 step 6): what chat can read changed.

Two best-effort channels, both after the database commit and without an outbox:
- the Redis stream `ai:events`, like legal_document.updated, for listeners inside the AI service (calculator);
- the signed callback to Spring Boot (integration spec 6.2), same envelope and retry schedule as job.finished.
"""

import asyncio
import json
import logging

from app.workers.callbacks import build_event, deliver_event

log = logging.getLogger(__name__)
EVENT_TYPE = "legal.corpus_changed"
_tasks: set[asyncio.Task] = set()


def pending_deliveries() -> list[asyncio.Task]:
    return list(_tasks)


class CorpusChangedNotifier:
    def __init__(self, redis, stream: str, deliver=deliver_event, stream_timeout: float = 2.0) -> None:
        self.redis = redis
        self.stream = stream
        self.deliver = deliver
        self.stream_timeout = stream_timeout

    async def corpus_changed(self, payload: dict, trace_id: str | None = None) -> dict:
        event = build_event(EVENT_TYPE, {"payload": payload}, trace_id)
        # The callback is scheduled first: a stuck Redis must not cost Spring Boot its event.
        task = asyncio.create_task(self._deliver(event))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        try:
            await asyncio.wait_for(
                self.redis.xadd(
                    self.stream,
                    {"type": EVENT_TYPE, "event_id": event["event_id"],
                     "payload": json.dumps(payload, ensure_ascii=False)},
                ),
                self.stream_timeout,
            )
        except TimeoutError:
            log.warning("legal.corpus_changed %s: adding to the event stream timed out after %ss",
                        event["event_id"], self.stream_timeout)
        except Exception:
            log.warning("legal.corpus_changed %s could not be added to the event stream", event["event_id"],
                        exc_info=True)
        return event

    async def _deliver(self, event: dict) -> None:
        try:
            if not await self.deliver(event):
                log.warning("legal.corpus_changed %s was not delivered to Spring Boot; it must re-read /ai/documents",
                            event["event_id"])
        except Exception:
            log.exception("legal.corpus_changed %s delivery crashed", event["event_id"])
