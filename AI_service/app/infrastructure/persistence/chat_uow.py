"""SQLAlchemy transaction adapter for chat use cases."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.chat_repository import SqlAlchemyChatRepository
from app.infrastructure.persistence.traces import trace_rows
from app.shared.tracing import TraceContext


class SqlAlchemyChatUnitOfWork:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def __aenter__(self):
        self.session = self.session_factory()
        await self.session.__aenter__()
        self.chat = SqlAlchemyChatRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        # Retain AsyncSession's cancellation-safe cleanup and rollback of uncommitted work.
        await self.session.__aexit__(exc_type, exc_value, traceback)

    async def commit(self) -> None:
        await self.session.commit()

    async def save_trace(self, trace: TraceContext) -> None:
        self.session.add_all(trace_rows(trace))
