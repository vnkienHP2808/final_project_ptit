"""Corpus suggestions (spec 2026-11-20-web-search §4.5): documents the web named and the corpus lacks. One open row per
document number; meeting it again counts it. A dismissed number is never reopened; an ingested one that is still
missing (added under another number) opens a new row."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import case, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.models import CorpusSuggestion

FIELDS = ("document_number", "title", "url", "domain", "kind")


def as_item(row: CorpusSuggestion) -> dict[str, Any]:
    return {"id": row.id, "document_number": row.document_number, "title": row.title, "url": row.url,
            "domain": row.domain, "kind": row.kind, "seen_count": row.seen_count, "first_seen_at": row.first_seen_at,
            "last_seen_at": row.last_seen_at, "status": row.status, "handled_by": row.handled_by,
            "handled_at": row.handled_at, "note": row.note}


class SqlAlchemyCorpusSuggestions:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def record(self, entries: list[dict[str, Any]]) -> None:
        if not entries:
            return
        now = datetime.now(UTC)
        async with self.session_factory() as session:
            numbers = {e["document_number"] for e in entries}
            dismissed = set(await session.scalars(select(CorpusSuggestion.document_number).where(
                CorpusSuggestion.document_number.in_(numbers), CorpusSuggestion.status == "dismissed")))
            for entry in entries:
                if entry["document_number"] in dismissed:
                    continue
                row = {key: entry[key] for key in FIELDS}
                statement = insert(CorpusSuggestion).values(**row, status="open", seen_count=1, first_seen_at=now,
                                                            last_seen_at=now)
                upgrade = (CorpusSuggestion.kind == "secondary") & (statement.excluded.kind == "official")
                # The partial index predicate as literal SQL: a bound "status = $n" matches the index only while
                # Postgres plans with the value; from a prepared statement's 6th run (generic plan) the upsert
                # fails (live 22/11, 6 numbers in one answer).
                await session.execute(statement.on_conflict_do_update(
                    index_elements=["document_number"], index_where=text("status = 'open'"),
                    set_={"seen_count": CorpusSuggestion.seen_count + 1, "last_seen_at": now,
                          # an official page replaces a secondary one; never the other way round
                          **{key: case((upgrade, getattr(statement.excluded, key)),
                                       else_=getattr(CorpusSuggestion, key))
                             for key in ("title", "url", "domain", "kind")}}))
            await session.commit()

    async def page(self, status: str | None, page: int, size: int) -> dict[str, Any]:
        query = select(CorpusSuggestion)
        if status:
            query = query.where(CorpusSuggestion.status == status)
        async with self.session_factory() as session:
            total = await session.scalar(select(func.count()).select_from(query.subquery()))
            rows = await session.scalars(query.order_by(CorpusSuggestion.seen_count.desc(),
                                                        CorpusSuggestion.last_seen_at.desc(), CorpusSuggestion.id)
                                         .offset((page - 1) * size).limit(size))
            return {"items": [as_item(r) for r in rows], "total": total or 0, "page": page, "size": size}

    async def update(self, suggestion_id: str, status: str, note: str | None, user_id: int | None) -> dict | None:
        async with self.session_factory() as session:
            row = await session.get(CorpusSuggestion, suggestion_id, with_for_update=True)
            if row is None:
                return None
            row.status, row.note, row.handled_by, row.handled_at = status, note, user_id, datetime.now(UTC)
            await session.flush()
            item = as_item(row)
            await session.commit()
            return item
