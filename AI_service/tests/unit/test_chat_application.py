"""Use-case tests use application ports without a database or HTTP server."""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.chat import ChatFileRecord, SessionRecord
from app.shared.errors import AccessDenied, Conflict, InvalidInput


class FakeUnitOfWork:
    def __init__(self, chat):
        self.chat = chat
        self.commit = AsyncMock()
        self.save_trace = AsyncMock()
        self.open = False
        self.exit_error = None

    async def __aenter__(self):
        self.open = True
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        self.open = False
        self.exit_error = exc_value


async def test_database_transaction_is_closed_while_workflow_runs_and_trace_is_saved():
    load = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(
                return_value=SessionRecord("s", 7, "Title", "active", {"industry": "retail"})
            ),
            acquire_session_lock=AsyncMock(return_value=True),
            release_session_lock=AsyncMock(),
            recent_history=AsyncMock(return_value=[{"role": "user", "content": "Previous question"}]),
        )
    )
    save = FakeUnitOfWork(
        SimpleNamespace(
            save_exchange=AsyncMock(return_value="reply-1"), set_session_status=AsyncMock(),
            release_session_lock=AsyncMock(),
        )
    )
    uows = iter([load, save])

    async def workflow(request, trace):
        assert not load.open and not save.open
        load.commit.assert_awaited_once()
        assert request["company_context"] == {"industry": "retail"}
        assert request["history"][0]["content"] == "Previous question"
        assert trace.session_id == "s"
        return {"answer": "Needs review", "needs_expert": True}

    result = await ChatService(lambda: next(uows), workflow, 4).ask("s", "Question", {}, 7)
    assert result["message_id"] == "reply-1"
    save.chat.set_session_status.assert_awaited_once_with("s", "pending_expert")
    save.save_trace.assert_awaited_once()
    save.commit.assert_awaited_once()
    assert not save.open


async def test_wrong_owner_exits_without_committing_or_running_workflow():
    uow = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
            acquire_session_lock=AsyncMock(return_value=True),
            release_session_lock=AsyncMock(),
        )
    )
    workflow = AsyncMock()
    with pytest.raises(AccessDenied):
        await ChatService(lambda: uow, workflow, 4).ask("s", "Question", {}, 8)
    uow.commit.assert_not_awaited()
    workflow.assert_not_awaited()
    assert not uow.open and isinstance(uow.exit_error, AccessDenied)


async def test_workflow_failure_does_not_open_a_reply_transaction():
    uow = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
            acquire_session_lock=AsyncMock(return_value=True),
            release_session_lock=AsyncMock(),
            recent_history=AsyncMock(return_value=[]),
        )
    )
    created = []

    def factory():
        created.append(uow)
        return uow

    workflow = AsyncMock(side_effect=RuntimeError("workflow failed"))
    with pytest.raises(RuntimeError, match="workflow failed"):
        await ChatService(factory, workflow, 4).ask("s", "Question", {}, 7)
    assert len(created) == 2 and not uow.open
    uow.chat.release_session_lock.assert_awaited_once_with("s")
    assert not hasattr(uow.chat, "save_exchange")


async def test_failed_reply_commit_closes_transaction_and_propagates_failure():
    load = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
            acquire_session_lock=AsyncMock(return_value=True),
            release_session_lock=AsyncMock(),
            recent_history=AsyncMock(return_value=[]),
        )
    )
    save = FakeUnitOfWork(
        SimpleNamespace(save_exchange=AsyncMock(return_value="reply-1"), release_session_lock=AsyncMock())
    )
    save.commit.side_effect = RuntimeError("commit failed")
    uows = iter([load, save])
    workflow = AsyncMock(return_value={"answer": "Answer", "needs_expert": False})
    with pytest.raises(RuntimeError, match="commit failed"):
        await ChatService(lambda: next(uows), workflow, 4).ask("s", "Question", {}, 7)
    assert not save.open and isinstance(save.exit_error, RuntimeError)


async def test_busy_session_is_rejected_before_the_workflow_runs():
    uow = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
            acquire_session_lock=AsyncMock(return_value=False),
        )
    )
    workflow = AsyncMock()
    with pytest.raises(Conflict) as exc:
        await ChatService(lambda: uow, workflow, 4).ask("s", "Question", {}, 7)
    assert exc.value.code == "session_busy"
    workflow.assert_not_awaited()
    uow.commit.assert_not_awaited()


async def test_successful_answer_releases_the_lock_in_the_save_transaction():
    load = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
            acquire_session_lock=AsyncMock(return_value=True),
            recent_history=AsyncMock(return_value=[]),
        )
    )
    save = FakeUnitOfWork(
        SimpleNamespace(
            save_exchange=AsyncMock(return_value="r"), set_session_status=AsyncMock(), release_session_lock=AsyncMock()
        )
    )
    uows = iter([load, save])
    service = ChatService(lambda: next(uows), AsyncMock(return_value={"answer": "A"}), 4, session_lock_seconds=30)
    await service.ask("s", "Question", {}, 7)
    until, now = load.chat.acquire_session_lock.await_args.args[1:]
    assert 29 <= (until - now).total_seconds() <= 31
    save.chat.release_session_lock.assert_awaited_once_with("s")


def attached(i):
    return ChatFileRecord(f"f{i}", "s", 7, f"tep-{i}.pdf", "text", 1, 5, f"chữ {i}", datetime.now(UTC))


def file_uows(found):
    load = FakeUnitOfWork(SimpleNamespace(
        get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "T", "active", {})),
        session_files=AsyncMock(return_value=found), acquire_session_lock=AsyncMock(return_value=True),
        release_session_lock=AsyncMock(), recent_history=AsyncMock(return_value=[])))
    save = FakeUnitOfWork(SimpleNamespace(save_exchange=AsyncMock(return_value="r"), set_session_status=AsyncMock(),
                                          release_session_lock=AsyncMock()))
    return load, save


async def test_attached_files_reach_the_workflow_in_the_order_asked_and_the_user_message():
    load, save = file_uows([attached(1), attached(2)])
    uows = iter([load, save])
    seen = {}

    async def workflow(request, trace):
        seen.update(request)
        return {"answer": "A"}

    await ChatService(lambda: next(uows), workflow, 4).ask("s", "Q", {}, 7, file_ids=["f2", "f1"])
    assert [(f["label"], f["id"], f["content"]) for f in seen["attached_files"]] == [
        ("F1", "f2", "chữ 2"), ("F2", "f1", "chữ 1")]
    saved = save.chat.save_exchange.await_args.args[2]
    assert saved["_user_files"] == [{"id": "f2", "name": "tep-2.pdf"}, {"id": "f1", "name": "tep-1.pdf"}]


async def test_a_file_not_in_the_session_stops_the_turn_before_the_lock():
    load, _ = file_uows([attached(1)])
    workflow = AsyncMock()
    with pytest.raises(InvalidInput) as caught:
        await ChatService(lambda: load, workflow, 4).ask("s", "Q", {}, 7, file_ids=["f1", "gone"])
    assert caught.value.code == "attachment_not_found"
    load.chat.acquire_session_lock.assert_not_awaited()
    workflow.assert_not_awaited()


async def test_file_turn_learns_from_the_question_only():
    # Review Focus 3: the answer may repeat what the file says; memory must never keep it
    load, save = file_uows([attached(1)])
    uows = iter([load, save])
    memory = SimpleNamespace(turn_context=AsyncMock(return_value={"enabled": True}), after_turn=AsyncMock())

    async def workflow(request, trace):
        return {"answer": "Tổng tiền trên hóa đơn là 10.800.000 đồng."}

    svc = ChatService(lambda: next(uows), workflow, 4, memory=memory)
    await svc.ask("s", "Tổng tiền?", {}, 7, file_ids=["f1"])
    await asyncio.gather(*svc._tasks)
    assert memory.after_turn.await_args.args[2] == ""


async def test_revenue_turn_learns_from_the_question_only():
    # spec 2026-12-07 §5: the company's figures never reach the long-term memory of an account
    uows = iter(file_uows([]))
    memory = SimpleNamespace(turn_context=AsyncMock(return_value={"enabled": True}), after_turn=AsyncMock())

    async def workflow(request, trace):
        return {"answer": "Doanh thu tháng 11/2026 là 111.674.550 đồng.", "intent": "business_data"}

    svc = ChatService(lambda: next(uows), workflow, 4, memory=memory)
    await svc.ask("s", "Doanh thu tháng 11?", {}, 7)
    await asyncio.gather(*svc._tasks)
    assert memory.after_turn.await_args.args[1:3] == ("Doanh thu tháng 11?", "")
