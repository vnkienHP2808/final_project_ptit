"""Spec 3.3: users read only their own sessions; reviewers also read sessions that carry review work."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.chat import SessionRecord, check_owner
from app.shared.errors import AccessDenied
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
    )
    service = ChatService(lambda: FakeUnitOfWork(repo), AsyncMock(), 4)
    assert (await service.history("s", B, can_review=True))["session_id"] == "s"
    repo.has_reviewable_messages.return_value = False
    with pytest.raises(AccessDenied):
        await service.history("s", B, can_review=True)
    with pytest.raises(AccessDenied):
        await service.history("s", B, can_review=False)
