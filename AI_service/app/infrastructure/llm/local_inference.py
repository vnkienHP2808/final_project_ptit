"""Bound shared local model work, including work left behind by an async timeout.

Cancelling to_thread cannot interrupt an already-running native kernel. Queued cancelled work must
not start later, and another local model must not overlap it on the small development GPU.
"""

import asyncio
import threading

_LOCAL_MODEL_LOCK = threading.Lock()


async def run_local_inference(operation, *args):
    cancelled = threading.Event()

    def work():
        with _LOCAL_MODEL_LOCK:
            if not cancelled.is_set():
                return operation(*args)
        return None  # the awaiting coroutine has already been cancelled

    try:
        return await asyncio.to_thread(work)
    except asyncio.CancelledError:
        cancelled.set()
        raise
