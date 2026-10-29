import pytest
from sqlalchemy import select

from app.auth import create_internal_token
from app.config import get_settings
from app.infrastructure.persistence.models import AITrace
from app.modules.tax_qa.workflows.schemas import ConversationResult
from tests.integration.test_jev_chat_api import jev_chat as mock_chat_fixture

jev_chat = mock_chat_fixture
pytestmark = pytest.mark.integration


async def send(chat, session_id, question, **kwargs):
    response = await chat.client.post("/ai/chat", json={"session_id": session_id, "question": question}, **kwargs)
    return response


async def test_generated_conversation_persists_model_trace_history_and_feedback(jev_chat, session_factory):
    sid = "social-http"
    jev_chat.provider.intent = "conversation"
    jev_chat.gateway.set("conversation", ConversationResult(route="reply", answer="Model trả lời giao tiếp."))
    turns = [
        ("Chào cậu", "greeting"),
        ("Em có thể giúp j được cho anh?", "capabilities"),
        ("Cảm ơn!", "thanks"),
        ("Tạm biệt", "goodbye"),
    ]
    trace_ids = []
    for question, _kind in turns:
        response = await send(jev_chat, sid, question)
        assert response.status_code == 200
        assert response.headers["server-timing"].startswith("chat;dur=")
        assert float(response.headers["server-timing"].split("=")[1]) >= 0
        result = response.json()
        assert result["status"] == "answered" and result["intent"] == "conversation"
        assert result["answer"] and result["citations"] == []
        trace_ids.append(result["trace_id"])
    assert len(jev_chat.provider.calls) == 4
    assert [c["task"] for c in jev_chat.gateway.calls] == ["conversation"] * 4
    history = (await jev_chat.client.get(f"/ai/chat/{sid}")).json()
    assert len(history["messages"]) == 8
    assert [m["intent"] for m in history["messages"] if m["role"] == "assistant"] == ["conversation"] * 4
    async with session_factory() as session:
        traces = list(await session.scalars(select(AITrace).where(AITrace.trace_id.in_(trace_ids))))
    model_traces = [t for t in traces if t.model_name]
    assert len(model_traces) == 8
    assert {t.node_name for t in model_traces} == {"jev_route_and_guard", "generate_conversation"}
    for name in ("chat_history_load", "chat_product_lookup", "chat_workflow_total", "qa_graph_total",
                 "chat_pre_persist_total", "chat_save_exchange"):
        phases = [t for t in traces if t.node_name == name]
        assert len(phases) == 4
        assert all(t.duration_ms >= 0 and t.estimated_cost == 0 for t in phases)
    assert all(t.input_tokens > 0 for t in traces if t.node_name == "generate_conversation")
    feedback = await jev_chat.client.post(
        f"/ai/chat/{sid}/messages/{result['message_id']}/feedback", json={"is_correct": True}
    )
    assert feedback.status_code == 200
    saved = (await jev_chat.client.get(f"/ai/chat/{sid}")).json()
    assert saved["messages"][-1]["is_correct"] is True


async def test_social_turns_do_not_break_followup_clarification_or_legal_citations(jev_chat):
    sid = "social-then-tax"
    jev_chat.provider.intent = "conversation"
    jev_chat.gateway.set("conversation", ConversationResult(route="reply", answer="Model chào hỏi."))
    hello = (await send(jev_chat, sid, "Chào cậu!")).json()
    assert hello["intent"] == "conversation"
    jev_chat.provider.intent = "tax_question"
    first = (await send(jev_chat, sid, "Tài sản áp dụng giới hạn nào?")).json()
    assert first["status"] == "needs_clarification"
    second = (await send(jev_chat, sid, "Chỉ dùng trong văn phòng.")).json()
    assert second["status"] == "answered" and second["citations"]
    calls = len(jev_chat.provider.calls), len(jev_chat.gateway.calls)
    jev_chat.provider.intent = "conversation"
    thanks = (await send(jev_chat, sid, "Cảm ơn cậu nhé!")).json()
    assert thanks["intent"] == "conversation"
    assert (len(jev_chat.provider.calls), len(jev_chat.gateway.calls)) == (calls[0] + 1, calls[1] + 1)
    history = (await jev_chat.client.get(f"/ai/chat/{sid}")).json()
    assert len(history["messages"]) == 8
    assert history["messages"][5]["citations"][0]["chunk_id"] == jev_chat.chunk_id


async def test_generated_replies_still_enforce_session_ownership(jev_chat):
    sid = "social-owned"
    jev_chat.provider.intent = "conversation"
    jev_chat.gateway.set("conversation", ConversationResult(route="reply", answer="Model chào hỏi."))
    assert (await send(jev_chat, sid, "Chào cậu")).status_code == 200
    token = create_internal_token(get_settings(), user_id="8")
    rejected = await send(jev_chat, sid, "Cảm ơn", headers={"Authorization": f"Bearer {token}"})
    assert rejected.status_code == 403
    history = (await jev_chat.client.get(f"/ai/chat/{sid}")).json()
    assert len(history["messages"]) == 2
    assert len(jev_chat.provider.calls) == 1 and len(jev_chat.gateway.calls) == 1


async def test_business_type_reply_receives_persisted_clarification_and_does_not_loop(
    jev_chat, monkeypatch, session_factory
):
    """Real HTTP/DB, deliberately wrong repeated provider decision: facts must win."""
    from app.modules.tax_qa.domain.clarification import clarification_for

    real_ask = jev_chat.provider.ask

    async def wrong_missing_type(state, questions, trace, node_name):
        result = await real_ask(state, questions, trace, node_name)
        if node_name == "jev_route_and_guard" and state["contexts"]:
            result["needs"] = {"noul": 0.99}
            result["field"] = {"choice": "business_type", "confidence": 0.99}
            result["evidence"] = {"choice": "C1", "confidence": 0.99}
        return result

    monkeypatch.setattr(jev_chat.provider, "ask", wrong_missing_type)
    sid = "business-type-followup"
    first = (await send(jev_chat, sid, "Tài sản áp dụng giới hạn nào?")).json()
    assert first["status"] == "needs_clarification"
    assert first["clarification"] == clarification_for("business_type")
    second = (await send(jev_chat, sid, "Cho doanh nghiệp")).json()
    assert second["status"] == "answered" and second["clarification"] is None
    routes = [s for s, _, n in jev_chat.provider.calls if n == "jev_route_and_guard"]
    assert routes[-1]["company_context"]["business_type"] == "Doanh nghiệp"
    assert clarification_for("business_type") in routes[-1]["history"][-1]["content"]
    history = (await jev_chat.client.get(f"/ai/chat/{sid}")).json()
    # API history keeps its existing separate fields; only model history combines them.
    assert history["messages"][1]["content"] == first["answer"]
    assert history["messages"][1]["clarification"] == first["clarification"]
    assert history["messages"][-1]["citations"]
    # Confirmation remains in the session profile even after a future history window rolls over.
    from app.infrastructure.persistence.models import ChatSession

    async with session_factory() as session:
        saved = await session.get(ChatSession, sid)
        assert saved.company_context == {"business_type": "Doanh nghiệp"}
