"""Spec 3.3: users read only their own sessions; reviewers also read sessions that carry review work."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.chat import SessionRecord, check_owner
from app.shared.errors import AccessDenied, Conflict, NotFound
from tests.unit.test_chat_application import FakeUnitOfWork

A, B, SERVICE = 7, 8, None


def session(owner):
    return SessionRecord("s", owner, "t", "active", {})


@pytest.mark.parametrize(
    ("caller", "owner", "ok"),
    [
        (A, A, True),
        (B, A, False),
        (SERVICE, A, False),
        (A, SERVICE, False),
        (B, SERVICE, False),
        (SERVICE, SERVICE, True),
    ],
)
def test_ownership_table(caller, owner, ok):
    if ok:
        check_owner(session(owner), caller)
    else:
        with pytest.raises(AccessDenied) as exc:
            check_owner(session(owner), caller)
        assert exc.value.code == "not_session_owner"


@pytest.mark.parametrize("owner", [A, SERVICE])
def test_reviewer_exception_applies_to_users_only(owner):
    check_owner(session(owner), B, reviewer=True)
    # A service principal never gets the reviewer exception; it only reads its own (user_id NULL) sessions.
    if owner is not SERVICE:
        with pytest.raises(AccessDenied):
            check_owner(session(owner), SERVICE, reviewer=True)


async def test_history_lets_a_reviewer_read_only_sessions_with_review_work():
    repo = SimpleNamespace(
        get_session=AsyncMock(return_value=session(A)),
        has_reviewable_messages=AsyncMock(return_value=True),
        messages_with_citations=AsyncMock(return_value=[]),
        session_files=AsyncMock(return_value=[]),
    )
    service = ChatService(lambda: FakeUnitOfWork(repo), AsyncMock(), 4)
    assert (await service.history("s", B, can_review=True))["session_id"] == "s"
    repo.has_reviewable_messages.return_value = False
    with pytest.raises(AccessDenied):
        await service.history("s", B, can_review=True)
    with pytest.raises(AccessDenied):
        await service.history("s", B, can_review=False)


async def test_only_the_owner_deletes_a_session_and_not_while_it_answers():
    """Users delete their own conversations (feedback 16/11); a reviewer may read another's, never delete it."""
    repo = SimpleNamespace(get_session=AsyncMock(return_value=session(A)), delete_session=AsyncMock(return_value=True))
    uow = FakeUnitOfWork(repo)
    service = ChatService(lambda: uow, AsyncMock(), 4)
    with pytest.raises(AccessDenied):
        await service.delete_session("s", B)
    repo.delete_session.assert_not_awaited()

    await service.delete_session("s", A)
    repo.delete_session.assert_awaited_once()
    assert repo.delete_session.await_args.args[0] == "s"

    repo.delete_session.return_value = False  # a turn holds the session lock
    with pytest.raises(Conflict) as busy:
        await service.delete_session("s", A)
    assert busy.value.code == "session_busy"

    repo.get_session.return_value = None
    with pytest.raises(NotFound):
        await service.delete_session("missing", A)


async def test_a_reviewer_reading_another_users_session_gets_no_live_cards():
    """Cards carry buttons that only the owner may press; a reviewer would only see 404s."""
    card = {"id": "a1", "label": "A1", "status": "proposed"}

    def repo():
        return SimpleNamespace(
            get_session=AsyncMock(return_value=session(A)),
            has_reviewable_messages=AsyncMock(return_value=True),
            messages_with_citations=AsyncMock(return_value=[{"role": "assistant", "content": "x", "actions": [card]},
                                                            {"role": "user", "content": "q"}]),
            session_files=AsyncMock(return_value=[]),
        )

    service = ChatService(lambda: FakeUnitOfWork(repo()), AsyncMock(), 4)
    owned = (await service.history("s", A))["messages"]
    assert owned[0]["actions"] == [card]
    reviewed = (await service.history("s", B, can_review=True))["messages"]
    assert all("actions" not in m for m in reviewed) and reviewed[0]["content"] == "x"
