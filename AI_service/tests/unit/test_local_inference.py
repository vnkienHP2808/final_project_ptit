"""Timeouts cannot leave overlapping native inference or execute an already-expired queued job."""

import asyncio
import threading

import pytest

from app.infrastructure.llm.local_inference import run_local_inference


async def test_cancelled_queued_inference_never_runs_after_the_current_job_finishes():
    started, release = threading.Event(), threading.Event()
    calls = []

    def active():
        started.set()
        release.wait(2)
        calls.append("active")
        return "ok"

    first = asyncio.create_task(run_local_inference(active))
    try:
        assert await asyncio.to_thread(started.wait, 1)
        queued = asyncio.create_task(run_local_inference(lambda: calls.append("expired")))
        await asyncio.sleep(0.02)
        queued.cancel()
        with pytest.raises(asyncio.CancelledError):
            await queued
    finally:
        release.set()
    assert await first == "ok"
    assert await run_local_inference(lambda: "next") == "next"
    assert calls == ["active"]


async def test_cancelling_active_call_cannot_let_next_model_overlap_native_work():
    started, release = threading.Event(), threading.Event()
    second_started = threading.Event()

    def active():
        started.set()
        release.wait(2)

    first = asyncio.create_task(run_local_inference(active))
    assert await asyncio.to_thread(started.wait, 1)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    second = asyncio.create_task(run_local_inference(second_started.set))
    try:
        await asyncio.sleep(0.02)
        assert not second_started.is_set()
    finally:
        release.set()
    await second
    assert second_started.is_set()


async def test_inference_exception_does_not_hold_the_resource_lock():
    def fail():
        raise RuntimeError("synthetic")

    with pytest.raises(RuntimeError, match="synthetic"):
        await run_local_inference(fail)
    assert await run_local_inference(lambda: 42) == 42
