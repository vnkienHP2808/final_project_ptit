"""PostgreSQL IdempotencyStore over chat_idempotency_keys; each call is its own short transaction."""

from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.models import ChatIdempotencyKey as Row
from app.modules.tax_qa.application.idempotency import Claim


class SqlAlchemyIdempotencyStore:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def claim(self, principal, key, request_hash, now: datetime, expires_at: datetime,
                    stale_before: datetime) -> Claim:
        async with self.session_factory() as session:
            await session.execute(delete(Row).where(Row.expires_at <= now))
            taken_over = await session.execute(
                update(Row)
                .where(Row.principal == principal, Row.key == key, Row.status == "running",
                       Row.request_hash == request_hash, Row.created_at < stale_before)
                .values(created_at=now, expires_at=expires_at)
                .returning(Row.key)
            )
            inserted = None
            if taken_over.scalar_one_or_none() is None:
                inserted = (
                    await session.execute(
                        insert(Row)
                        .values(principal=principal, key=key, request_hash=request_hash, status="running",
                                created_at=now, expires_at=expires_at)
                        .on_conflict_do_nothing()
                        .returning(Row.key)
                    )
                ).scalar_one_or_none()
                if inserted is None:
                    row = (
                        await session.execute(select(Row).where(Row.principal == principal, Row.key == key))
                    ).scalar_one_or_none()
                    await session.commit()
                    if row is None:
                        return Claim("running")  # deleted between the insert and the read; the client retries
                    if row.request_hash != request_hash:
                        return Claim("mismatch")
                    return Claim("done", row.response) if row.status == "done" else Claim("running")
            await session.commit()
            return Claim("new")

    async def complete(self, principal, key, message_id, response) -> None:
        async with self.session_factory() as session:
            await session.execute(
                update(Row)
                .where(Row.principal == principal, Row.key == key)
                .values(status="done", message_id=message_id, response=response)
            )
            await session.commit()

    async def release(self, principal, key) -> None:
        async with self.session_factory() as session:
            await session.execute(
                delete(Row).where(Row.principal == principal, Row.key == key, Row.status == "running")
            )
            await session.commit()
