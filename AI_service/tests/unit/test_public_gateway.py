import asyncio
import json
import time
from dataclasses import replace
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import jwt
import pytest

from deploy.public_gateway import COOKIE, PublicSettings, create_app, create_public_app


@pytest.fixture
def settings(tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>public test</html>")
    return PublicSettings(
        origin="https://chat.test",
        internal_secret="internal-test-credential-32-characters",
        cookie_secret="browser-test-credential-32-characters",
        limits_db=str(tmp_path / "limits.sqlite3"),
        static_dir=str(static),
    )


def client(settings, handler):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(settings, transport=httpx.MockTransport(handler))),
        base_url=settings.origin,
    )


def body():
    return {"session_id": f"ui-test-{uuid4()}", "question": "user original input"}


async def test_guest_cookie_required_before_any_outbound_request(settings):
    def forbidden(request):
        pytest.fail("Uninitialized browser called backend")

    async with client(settings, forbidden) as c:
        response = await c.post("/dev-api/live/ai/chat", json=body())
        assert response.status_code == 428
        config = await c.get("/dev-api/config")
        assert config.json()["public_mode"] is True and config.json()["live_enabled"] is True
        cookie = config.headers["set-cookie"].lower()
        assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
        assert settings.internal_secret not in config.text + cookie


async def test_per_browser_principals_and_input_preserved_without_exposing_tokens(settings):
    seen = []

    def backend(request):
        token = request.headers["authorization"].split()[1]
        claims = jwt.decode(token, settings.internal_secret, algorithms=["HS256"], issuer=settings.issuer)
        assert claims["roles"] == [] and 0 < int(claims["sub"]) < 2**63
        assert claims["exp"] - claims["iat"] == 150
        seen.append((claims["sub"], json.loads(request.content)))
        return httpx.Response(200, json={"answer": "backend response", "status": "answered"})

    req = body()
    async with client(settings, backend) as a, client(settings, backend) as b:
        await a.get("/dev-api/config")
        await b.get("/dev-api/config")
        for c in [a, a, b]:
            response = await c.post("/dev-api/live/ai/chat", json=req)
            assert response.json()["answer"] == "backend response"
            assert "authorization" not in response.headers and COOKIE not in response.headers
            assert response.headers["cache-control"] == "no-store"
    assert seen[0][0] == seen[1][0] != seen[2][0]
    assert all(x[1]["question"] == req["question"] for x in seen)


async def test_forged_guest_does_not_obtain_a_service_token(settings):
    async with client(settings, lambda _: pytest.fail("Forged cookie forwarded")) as c:
        c.cookies.set(
            COOKIE,
            jwt.encode({"sub": "7", "exp": 9999999999}, "wrong-browser-secret-at-least-32-bytes", algorithm="HS256"),
        )
        assert (await c.post("/dev-api/live/ai/chat", json=body())).status_code == 428


async def test_gateway_clock_ahead_does_not_create_a_future_issued_backend_token(settings, monkeypatch):
    import deploy.public_gateway as gateway

    now = time.time()
    async with client(settings, lambda request: httpx.Response(200, json={})) as c:
        # The browser cookie is issued/verified on the same host; initialize it first.
        await c.get("/dev-api/config")

        def backend(request):
            token = request.headers["authorization"].split()[1]
            claims = jwt.decode(token, settings.internal_secret, algorithms=["HS256"], issuer=settings.issuer)
            assert claims["iat"] < now and claims["exp"] > now
            return httpx.Response(200, json={"status": "answered"})

        monkeypatch.setattr(gateway, "time", SimpleNamespace(time=lambda: now + 5))
        # Use the same app factory but replace its controlled outbound transport handler.
        transport = httpx.MockTransport(backend)
        app = create_app(settings, transport=transport)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=settings.origin) as ahead:
            ahead.cookies.update(c.cookies)
            assert (await ahead.post("/dev-api/live/ai/chat", json=body())).status_code == 200


async def test_host_origin_routes_and_body_limits_block_before_forwarding(settings):
    async with client(settings, lambda _: pytest.fail("Forbidden request forwarded")) as c:
        await c.get("/dev-api/config")
        assert (await c.get("/dev-api/config", headers={"host": "evil.test"})).status_code == 400
        assert (
            await c.post("/dev-api/live/ai/chat", json=body(), headers={"origin": "https://evil.test"})
        ).status_code == 403
        assert (
            await c.post("/dev-api/live/ai/chat", json=body(), headers={"sec-fetch-site": "cross-site"})
        ).status_code == 403
        assert (await c.post("/dev-api/live/ai/documents", json={})).status_code == 404
        assert (await c.post("/dev-api/mock/ai/chat", json=body())).status_code == 404
        assert (
            await c.post("/dev-api/live/ai/chat", json={**body(), "session_id": "private-dev-session"})
        ).status_code == 422

        async def chunks():
            yield b"a" * 20000
            yield b"b" * 20000

        assert (await c.post("/dev-api/live/ai/chat", content=chunks())).status_code == 413


async def test_daily_cap_survives_app_restart(settings):
    settings = replace(settings, daily_chats=2)
    calls = []

    def backend(request):
        calls.append(request)
        return httpx.Response(200, json={"status": "answered"})

    async with client(settings, backend) as first:
        await first.get("/dev-api/config")
        for _ in range(2):
            assert (await first.post("/dev-api/live/ai/chat", json=body())).status_code == 200
    async with client(settings, backend) as restarted:
        await restarted.get("/dev-api/config")
        blocked = await restarted.post("/dev-api/live/ai/chat", json=body())
        assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0
    assert len(calls) == 2


async def test_replacing_browser_cookie_cannot_bypass_ip_limit(settings):
    settings = replace(settings, chats_per_minute=1)
    calls = []

    def backend(request):
        calls.append(request)
        return httpx.Response(200, json={})

    async with client(settings, backend) as c:
        await c.get("/dev-api/config")
        assert (await c.post("/dev-api/live/ai/chat", json=body())).status_code == 200
        c.cookies.clear()
        await c.get("/dev-api/config")
        assert (await c.post("/dev-api/live/ai/chat", json=body())).status_code == 429
    assert len(calls) == 1


@pytest.mark.parametrize("failure", [401, 302, "connection"])
async def test_backend_failure_is_sanitized_and_never_retried(settings, failure):
    calls = []

    def backend(request):
        calls.append(request)
        if failure == "connection":
            raise httpx.ConnectError("private backend diagnostic", request=request)
        return httpx.Response(failure, json={"detail": "private backend diagnostic"})

    async with client(settings, backend) as c:
        await c.get("/dev-api/config")
        response = await c.post("/dev-api/live/ai/chat", json=body())
        assert response.status_code == (503 if failure == "connection" else 502)
        assert "private backend diagnostic" not in response.text
    assert len(calls) == 1


async def test_concurrency_limit_rejects_without_queueing_another_model_request(settings):
    settings = replace(settings, concurrency=1)
    entered, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def backend(request):
        calls.append(request)
        entered.set()
        await release.wait()
        return httpx.Response(200, json={})

    async with client(settings, backend) as c:
        await c.get("/dev-api/config")
        first = asyncio.create_task(c.post("/dev-api/live/ai/chat", json=body()))
        await entered.wait()
        blocked = await c.post("/dev-api/live/ai/chat", json=body())
        assert blocked.status_code == 429
        release.set()
        assert (await first).status_code == 200
    assert len(calls) == 1


def test_configuration_fails_closed(monkeypatch, settings):
    monkeypatch.delenv("CHAT_PUBLIC_ENABLED", raising=False)
    with pytest.raises(RuntimeError):
        create_public_app()
    for change in [{"origin": "http://chat.test"}, {"upstream": "http://outside.test"}, {"cookie_secret": "short"}]:
        with pytest.raises(ValueError):
            replace(settings, **change)


async def test_chat_forwards_a_valid_browser_idempotency_key_or_generates_one(settings):
    seen = []

    def backend(request):
        seen.append(request.headers.get("idempotency-key"))
        return httpx.Response(200, json={"status": "answered"})

    supplied = str(uuid4())
    async with client(settings, backend) as c:
        await c.get("/dev-api/config")
        for headers in ({"Idempotency-Key": supplied}, {"Idempotency-Key": "not-a-uuid"}, {}):
            assert (await c.post("/dev-api/live/ai/chat", json=body(), headers=headers)).status_code == 200
    assert seen[0] == supplied
    assert seen[1] and seen[1] != "not-a-uuid" and str(UUID(seen[1])) == seen[1]
    assert seen[2] and str(UUID(seen[2])) == seen[2] and seen[2] != seen[1]
