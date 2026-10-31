from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_policy
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.models import AITrace

router = APIRouter(prefix="/ai/admin", tags=["admin"], dependencies=[Depends(require_policy("admin_usage"))])


@router.get("/usage")
async def usage(
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Token usage (and estimated cost) per flow and per model, from ai_traces."""
    end = datetime.combine(date_to or date.today(), time.max, tzinfo=UTC)
    start = datetime.combine(date_from or (end.date() - timedelta(days=30)), time.min, tzinfo=UTC)
    window = (AITrace.created_at >= start, AITrace.created_at <= end)

    def aggregate(column):
        return (
            select(
                column.label("key"),
                func.count().label("calls"),
                func.coalesce(func.sum(AITrace.input_tokens), 0).label("input_tokens"),
                func.coalesce(func.sum(AITrace.output_tokens), 0).label("output_tokens"),
                func.coalesce(func.sum(AITrace.estimated_cost), 0).label("estimated_cost"),
                func.count().filter(AITrace.used_fallback.is_(True)).label("fallbacks"),
            )
            .where(*window, AITrace.model_name.is_not(None))
            .group_by(column)
            .order_by(column)
        )

    def rows(result) -> list[dict]:
        return [dict(row._mapping) for row in result]

    return {
        "from": start.date(),
        "to": end.date(),
        "by_flow": rows(await session.execute(aggregate(AITrace.flow))),
        "by_model": rows(await session.execute(aggregate(AITrace.model_name))),
    }
