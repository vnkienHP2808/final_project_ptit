"""Startup opens the provider connection and the database pool with no model call; a failure never blocks startup."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI
from openai import AsyncOpenAI

from app.config import Settings
from app.entrypoints import lifespan as startup
from app.infrastructure.llm import gateway as gateway_module
from app.infrastructure.llm.gateway import LLMGateway, make_client


class FakeSession:
    def __init__(self, statements):
        self.statements = statements

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def execute(self, statement):
        self.statements.append(str(statement))


def started(monkeypatch, *, enabled, warm=None, database_fails=False):
    settings = Settings(_env_file=None, embedding_provider="local", connection_warmup_on_startup=enabled)
    gateway = SimpleNamespace(warm_connection=warm or AsyncMock(return_value=200))
    statements = []

    def factory():
        if database_fails:
            raise ConnectionRefusedError
        return FakeSession(statements)

    monkeypatch.setattr(startup, "get_settings", lambda: settings)
    monkeypatch.setattr(startup, "get_embedding_service", lambda: SimpleNamespace(warmup=AsyncMock()))
    monkeypatch.setattr(startup, "get_conversation_screen", lambda: None)
    monkeypatch.setattr(startup, "get_gateway", lambda: gateway)
    monkeypatch.setattr(startup, "get_session_factory", lambda: factory)
    return gateway, statements


async def test_flag_off_opens_nothing(monkeypatch):
    gateway, statements = started(monkeypatch, enabled=False)
    application = FastAPI()
    async with startup.lifespan(application):
        assert application.state.connection_warmup is None
    gateway.warm_connection.assert_not_awaited()
    assert statements == []


async def test_startup_opens_the_provider_connection_and_the_database_pool(monkeypatch):
    gateway, statements = started(monkeypatch, enabled=True)
    application = FastAPI()
    async with startup.lifespan(application):
        assert application.state.embedding_ready is True
        warmup = application.state.connection_warmup
        assert warmup["llm"]["result"] == 200 and warmup["database"]["result"] == "ok"
    gateway.warm_connection.assert_awaited_once()
    assert statements == ["SELECT 1"]


async def test_a_failed_warmup_is_recorded_and_startup_goes_on(monkeypatch):
    started(monkeypatch, enabled=True, warm=AsyncMock(side_effect=httpx.ConnectError("down")), database_fails=True)
    application = FastAPI()
    async with startup.lifespan(application):
        assert application.state.embedding_ready is True
        warmup = application.state.connection_warmup
        assert warmup["llm"]["result"] == "ConnectError"
        assert warmup["database"]["result"] == "ConnectionRefusedError"


@pytest.mark.parametrize("status", [200, 401])
async def test_warm_connection_is_one_free_request_and_any_status_counts(status):
    seen = []

    def handler(request):
        seen.append((request.method, request.url.path))
        return httpx.Response(status, json={"data": {}} if status == 200 else {"error": {"message": "no key"}})

    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key="test", max_retries=0,
                         http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    gateway = LLMGateway(Settings(_env_file=None), client=client)
    assert await gateway.warm_connection() == status
    assert seen == [("GET", "/api/v1/key")]  # no chat completion, so no tokens are billed


def test_idle_provider_connections_are_kept_longer_than_the_sdk_default(monkeypatch):
    captured = {}

    def fake_http_client(**kwargs):
        captured.update(kwargs)
        return httpx.AsyncClient()

    monkeypatch.setattr(gateway_module, "DefaultAsyncHttpxClient", fake_http_client)
    make_client(Settings(_env_file=None, llm_keepalive_seconds=45))
    assert captured["limits"].keepalive_expiry == 45
