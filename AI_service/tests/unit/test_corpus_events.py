"""legal.corpus_changed reaches the Redis event stream and the signed Spring Boot callback with one event_id."""

import asyncio
import json
import logging

from fakeredis import aioredis as fakeredis_aio

from app.workers.corpus_events import EVENT_TYPE, CorpusChangedNotifier, pending_deliveries

PAYLOAD = {"document_id": "d", "version_id": "v", "action": "publish", "related_document_ids": ["a"],
           "tax_types": ["VAT"]}


async def test_event_goes_to_the_stream_and_the_callback_with_one_event_id():
    redis = fakeredis_aio.FakeRedis(decode_responses=True)
    delivered = []

    async def deliver(event):
        delivered.append(event)
        return True

    event = await CorpusChangedNotifier(redis, "ai:events", deliver=deliver).corpus_changed(PAYLOAD, "trace-1")
    await asyncio.gather(*pending_deliveries())
    assert set(event) == {"event_id", "event_type", "payload", "trace_id", "occurred_at"}
    assert event["event_type"] == EVENT_TYPE == "legal.corpus_changed"
    assert event["payload"] == PAYLOAD and event["trace_id"] == "trace-1"
    [(_, fields)] = await redis.xrange("ai:events")
    assert fields["type"] == EVENT_TYPE and fields["event_id"] == event["event_id"]
    assert json.loads(fields["payload"]) == PAYLOAD
    assert delivered == [event]


async def test_stream_and_callback_failures_never_raise(caplog):
    class BrokenRedis:
        async def xadd(self, *args, **kwargs):
            raise ConnectionError("redis down")

    async def deliver(event):
        return False

    with caplog.at_level(logging.WARNING):
        event = await CorpusChangedNotifier(BrokenRedis(), "ai:events", deliver=deliver).corpus_changed(PAYLOAD)
        await asyncio.gather(*pending_deliveries())
    assert event["payload"] == PAYLOAD
    assert "not delivered" in caplog.text and "stream" in caplog.text


async def test_a_hanging_stream_neither_blocks_the_request_nor_the_callback(caplog):
    class HangingRedis:
        async def xadd(self, *args, **kwargs):
            await asyncio.Event().wait()  # never answers

    delivered = []

    async def deliver(event):
        delivered.append(event)
        return True

    notifier = CorpusChangedNotifier(HangingRedis(), "ai:events", deliver=deliver, stream_timeout=0.05)
    with caplog.at_level(logging.WARNING):
        event = await asyncio.wait_for(notifier.corpus_changed(PAYLOAD), 1)
        await asyncio.gather(*pending_deliveries())
    assert delivered == [event]
    assert "timed out" in caplog.text
