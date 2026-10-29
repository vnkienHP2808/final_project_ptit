"""Persisted multi-turn task frames + real read-only ERP, deterministic rewrite, no paid calls."""

from datetime import date
from functools import partial
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.infrastructure.erp.reader import ERPDataTool, get_erp_engine
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.infrastructure.persistence.models import ChatMessage
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.clarification import clarification_for
from app.modules.tax_qa.domain.conversation_memory import completed_memory, conversation_view
from app.modules.tax_qa.workflows.nodes.task_context import make_nodes as binding_nodes
from app.modules.tax_qa.workflows.nodes.understanding import make_nodes
from app.modules.tax_qa.workflows.request_units import unit_sources

pytestmark = pytest.mark.integration


async def test_product_task_survives_two_clarifications_followup_and_new_topic_in_real_storage(session_factory):
    if not get_settings().erp_read_database_url:
        pytest.skip("Local ERP reader has not been provisioned")
    reader = ERPDataTool()
    modes = iter(["new_topic", "clarification", "clarification", "follow_up", "new_topic"])
    pending = iter(["tax_method", "product_form", None, None, None])
    bound_ids, root_ids, traces = [], [], []

    async def workflow(request, trace):
        mode, field = next(modes), next(pending)
        s = {**request, "on_date": date(2026, 10, 28), "tax_type": "VAT", "source_type": "legal"}
        old = conversation_view(s)["requests"]
        related = [old[-1]["turn_id"]] if mode != "new_topic" else []
        source_turn = old[-1]["task"]["root_turn_ids"][0] if mode == "clarification" else s["current_turn_id"]
        source = next(x["source_id"] for x in unit_sources(s) if x["source_turn_id"] == source_turn)
        payload = {"query": "Thuế GTGT trà xanh", "keywords": [], "search_queries": [], "requested_outputs": [],
            "conversation": {"mode": mode, "related_turn_ids": related, "fact_ids": [], "facts": [],
                             "tax_type": "VAT", "inherit_date_from": None},
            "units": [{"source_id": source, "query": "Thuế GTGT trà xanh", "fallback_query": "Thuế GTGT hàng hóa",
                       "tax_type": "VAT", "keywords": []}]}
        gateway = SimpleNamespace(structured_completion=AsyncMock(side_effect=
            lambda task, system, user, schema, **kwargs: schema.model_validate(payload)))
        dependencies = TaxQADeps(gateway, None, get_settings(), PromptVersions(rewrite="v17"), product_reader=reader)
        s.update(await make_nodes(dependencies, trace)["rewrite_query"](s))
        assert not s.get("response")
        s.update(await binding_nodes(dependencies, trace)["bind_task_context"](s))
        assert not s.get("response")
        bound_ids.append([p["id"] for p in s.get("selected_products", [])])
        result = {"answer": "Synthetic task test; not a legal answer.", "citations": [], "confidence": 0,
                  "needs_expert": False, "intent": "tax_question", "status": "needs_clarification" if field else
                  "answered", "clarification": clarification_for(field) if field else None, "trace_id": trace.trace_id}
        result["_conversation_state"] = completed_memory(s, result)
        if s.get("product_resolution"):
            result["product_resolution"] = s["product_resolution"]
        root_ids.append(result["_conversation_state"]["requests"][-1]["task"]["root_turn_ids"])
        traces.append(trace)
        gateway.structured_completion.assert_awaited_once()
        return result

    service = ChatService(partial(SqlAlchemyChatUnitOfWork, session_factory), workflow, 12, reader)
    session_id = "task-memory-test-" + uuid4().hex
    try:
        questions = ["Trà xanh bên anh bán thì thuế GTGT bao nhiêu?", "Khấu trừ",
                     "Đồ uống đóng chai đã chế biến.", "Thế còn nhập khẩu?", "Thuế TNDN tính theo công thức nào?"]
        for question in questions:
            response = await service.ask(session_id, question, {}, 771)
            assert "_conversation_state" not in response
        assert bound_ids == [[2], [2], [2], [2], []]
        assert all(ids == root_ids[0] for ids in root_ids[:4])
        assert root_ids[4] != root_ids[0]
        async with session_factory() as db:
            messages = list((await db.scalars(select(ChatMessage).where(
                ChatMessage.session_id == session_id).order_by(ChatMessage.created_at, ChatMessage.id))).all())
            assistants = [m for m in messages if m.role == "assistant"]
            assert len(assistants) == 5
            final = assistants[-1].conversation_state
            assert len(final["requests"]) == 5
            assert final["requests"][-1]["task"]["entity_refs"] == []
            assert final["requests"][-2]["task"]["entity_refs"][0]["id"] == 2
            assert all(m.conversation_state["requests"][-1]["question"] == questions[i]
                       for i, m in enumerate(assistants))
        assert all(not event.model_name for trace in traces for event in trace.events)
    finally:
        await get_erp_engine().dispose()
