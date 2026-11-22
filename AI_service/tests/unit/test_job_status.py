"""A job that finished with per-item errors is partial_failed, not done (19/11: a scan whose model batches all failed
was reported done)."""

import pytest

import app.workers.consumer as consumer


class Session:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class Job:
    id, job_type = "j1", "tax_scan"


FAILED_BATCH = {"scanned": 3, "errors": [{"code": "batch_failed"}]}


@pytest.mark.parametrize(("result", "status"), [({"scanned": 3, "errors": []}, "done"),
                                                (FAILED_BATCH, "partial_failed")])
async def test_a_job_with_item_errors_is_partial_failed(monkeypatch, result, status):
    finished = []

    async def claim(session, job_id, stale_before):
        return Job()

    async def finish(session, job, status, result=None, errors=None):
        finished.append((status, result))

    async def handler(job):
        return result

    monkeypatch.setattr(consumer, "get_session_factory", lambda: Session)
    monkeypatch.setattr(consumer, "claim_job", claim)
    monkeypatch.setattr(consumer, "finish_job", finish)
    monkeypatch.setattr(consumer, "schedule_callback", lambda job: None)
    monkeypatch.setitem(consumer.HANDLERS, "tax_scan", handler)
    assert await consumer.process_job("j1") is True
    assert finished == [(status, result)]
