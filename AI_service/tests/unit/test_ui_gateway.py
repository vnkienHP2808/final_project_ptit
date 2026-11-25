"""The development UI cannot spend model credit unless the server explicitly enables live mode."""

from uuid import uuid4

import httpx
import pytest

from app.entrypoints.schemas import ChatResponse
from devtools.ui_gateway import create_app


@pytest.fixture
async def client():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="http://127.0.0.1:8010"
    ) as c:
        yield c


async def test_default_blocks_live_before_opening_a_client(client, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("A disabled live request constructed an outbound client")

    monkeypatch.setattr(httpx, "AsyncClient", forbidden)
    sid = f"ui-test-{uuid4()}"
    assert (await client.get("/dev-api/config")).json()["live_enabled"] is False
    for method, path, body in [
        ("POST", "/dev-api/live/ai/chat", {"session_id": sid, "question": "test"}),
        ("GET", f"/dev-api/live/ai/chat/{sid}", None),
        ("POST", f"/dev-api/live/ai/chat/{sid}/messages/{uuid4()}/feedback", {"is_correct": False}),
    ]:
        assert (await client.request(method, path, json=body)).status_code == 403


async def test_mock_followup_history_and_feedback_are_self_contained(client):
    body = {"session_id": "demo-session", "question": "synthetic asset question"}
    first = (await client.post("/dev-api/mock/ai/chat?scenario=clarification", json=body)).json()
    assert ChatResponse.model_validate(first).status == "needs_clarification"
    body["question"] = "user supplied purpose"
    second = (await client.post("/dev-api/mock/ai/chat?scenario=clarification", json=body)).json()
    assert ChatResponse.model_validate(second).status == "answered" and second["citations"]
    mid = second["message_id"]
    response = await client.post(
        f"/dev-api/mock/ai/chat/demo-session/messages/{mid}/feedback", json={"is_correct": False, "note": "check this"}
    )
    assert response.json()["status"] == "pending_expert"
    history = (await client.get("/dev-api/mock/ai/chat/demo-session")).json()
    assert len(history["messages"]) == 4
    assert history["messages"][-1]["message_id"] == mid
    assert history["messages"][-1]["is_correct"] is False
    assert history["messages"][-1]["needs_expert"] is True
    assert (
        await client.post(f"/dev-api/mock/ai/chat/another-session/messages/{mid}/feedback", json={"is_correct": True})
    ).status_code == 404


@pytest.mark.parametrize(
    "scenario,status,expert",
    [
        ("answered", "answered", False),
        ("out_of_scope", "out_of_scope", False),
        ("insufficient", "insufficient_evidence", False),
        ("expert", "answered", True),
        ("error", "error", False),
    ],
)
async def test_scenarios_match_the_real_response_schema(client, scenario, status, expert):
    response = await client.post(
        f"/dev-api/mock/ai/chat?scenario={scenario}", json={"session_id": "isolated", "question": "test"}
    )
    result = ChatResponse.model_validate(response.json())
    assert result.status == status and result.needs_expert is expert
    assert result.citation_check["paid_calls"] == 0


async def test_untrusted_origins_unknown_routes_and_auth_failure(client):
    assert (await client.get("/dev-api/config", headers={"Origin": "https://untrusted.example"})).status_code == 403
    assert (await client.get("/dev-api/config", headers={"Host": "untrusted.example"})).status_code == 403
    assert (
        await client.post(
            "/dev-api/mock/ai/chat?scenario=unauthorized", json={"session_id": "demo", "question": "test"}
        )
    ).status_code == 401
    assert (await client.post("/dev-api/live/ai/documents", json={})).status_code == 404
    assert (await client.get("/dev-api/mock/ai/chat/absent")).status_code == 404


@pytest.mark.parametrize("upstream", ["https://remote.example", "http://127.0.0.1/admin", "http://user:pass@localhost"])
def test_no_arbitrary_upstream_proxy(upstream):
    with pytest.raises(ValueError):
        create_app(upstream=upstream)


async def test_enabled_gateway_preserves_auth_and_never_retries(respx_mock, monkeypatch):
    from app import config
    from app.config import Settings

    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: Settings(_env_file=None, internal_jwt_secret="synthetic-test-secret-with-32-bytes"),
    )
    route = respx_mock.post("http://127.0.0.1:8000/ai/chat").mock(
        return_value=httpx.Response(401, json={"detail": "expired"})
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(allow_live=True)), base_url="http://127.0.0.1:8010"
    ) as c:
        response = await c.post("/dev-api/live/ai/chat", json={"session_id": f"ui-test-{uuid4()}", "question": "test"})
    assert response.status_code == 401 and route.call_count == 1
    assert route.calls[0].request.headers["Authorization"].startswith("Bearer ")
    assert "Bearer" not in response.text and "synthetic-test-secret" not in response.text
