"""The session lock is atomic and expires on its own (Review Focus 2)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.infrastructure.persistence.chat_repository import SqlAlchemyChatRepository
from app.infrastructure.persistence.models import ChatSession

pytestmark = pytest.mark.integration


async def test_second_lock_is_refused_until_release_or_expiry(session_factory) -> None:
    async with session_factory() as session:
        session.add(ChatSession(id="lock-1", user_id=7, title="t", status="active", company_context={}))
        await session.commit()
    now = datetime.now(UTC)
    async with session_factory() as session:
        repo = SqlAlchemyChatRepository(session)
        assert await repo.acquire_session_lock("lock-1", now + timedelta(seconds=70), now) is True
        await session.commit()
    async with session_factory() as session:
        repo = SqlAlchemyChatRepository(session)
        assert await repo.acquire_session_lock("lock-1", now + timedelta(seconds=70), now) is False
        later = now + timedelta(seconds=71)
        assert await repo.acquire_session_lock("lock-1", later + timedelta(seconds=70), later) is True
        await repo.release_session_lock("lock-1")
        await session.commit()
    async with session_factory() as session:
        repo = SqlAlchemyChatRepository(session)
        assert await repo.acquire_session_lock("lock-1", now + timedelta(seconds=70), now) is True
