"""UI gateway -> authenticated real chat API/DB, with fake JEV/LLM only (no paid providers)."""

from uuid import uuid4

import httpx
import pytest

from devtools.ui_gateway import create_app
from tests.integration.test_jev_chat_api import jev_chat as mock_chat_fixture

jev_chat = mock_chat_fixture

pytestmark = pytest.mark.integration


async def test_gateway_to_real_chat_followup_history_feedback(jev_chat, respx_mock):
    async def upstream(request):
        return await jev_chat.client.request(
            request.method, request.url.raw_path.decode(), content=request.content, headers=dict(request.headers)
        )

    route = respx_mock.route(host="127.0.0.1", port=8000).mock(side_effect=upstream)
    sid = f"ui-test-{uuid4()}"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(allow_live=True)), base_url="http://127.0.0.1:8010"
    ) as client:
        first = await client.post(
            "/dev-api/live/ai/chat", json={"session_id": sid, "question": "Tài sản áp dụng mức nào?"}
        )
        assert first.status_code == 200 and first.json()["status"] == "needs_clarification"
        second = await client.post(
            "/dev-api/live/ai/chat", json={"session_id": sid, "question": "Chỉ sử dụng trong văn phòng."}
        )
        assert second.status_code == 200 and second.json()["status"] == "answered"
        mid = second.json()["message_id"]
        saved = await client.post(
            f"/dev-api/live/ai/chat/{sid}/messages/{mid}/feedback",
            json={"is_correct": False, "note": "synthetic UI feedback"},
        )
        assert saved.status_code == 200
        history = await client.get(f"/dev-api/live/ai/chat/{sid}")
        assert history.status_code == 200
        messages = history.json()["messages"]
        assert len(messages) == 4 and messages[-1]["message_id"] == mid
        assert messages[-1]["citations"] and messages[-1]["is_correct"] is False
    assert route.call_count == 4
