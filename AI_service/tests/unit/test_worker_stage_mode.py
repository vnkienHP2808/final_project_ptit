"""The document_ingestion job runs drafts in stage mode; jobs queued before the change keep publish mode."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import app.bootstrap as bootstrap
from app.workers.consumer import document_ingestion


def fake_pipeline(monkeypatch):
    fake = SimpleNamespace(run=AsyncMock(return_value={"ok": True}))
    monkeypatch.setattr(bootstrap, "get_ingestion_pipeline", lambda: fake)
    return fake


async def test_stage_jobs_run_the_pipeline_in_stage_mode(monkeypatch):
    fake = fake_pipeline(monkeypatch)
    job = SimpleNamespace(id="j", trace_id="t", scope={"document_id": "d", "version_id": "v", "mode": "stage"})
    assert await document_ingestion(job) == {"ok": True}
    args, kwargs = fake.run.await_args
    assert args[0] == "d" and kwargs["mode"] == "stage" and kwargs["version_id"] == "v"


async def test_jobs_without_a_mode_keep_the_publish_behaviour_without_metadata(monkeypatch):
    """No producer sends metadata any more (POST /ai/documents goes through drafts): a legacy scope's metadata is
    ignored and the stored document is ingested in publish mode."""
    fake = fake_pipeline(monkeypatch)
    scope = {"document_id": "d", "replaces": ["x"], "metadata": {"title": "T"}}
    job = SimpleNamespace(id="j", trace_id="t", scope=scope)
    await document_ingestion(job)
    args, kwargs = fake.run.await_args
    assert args[:2] == ("d", ["x"]) and kwargs == {}
