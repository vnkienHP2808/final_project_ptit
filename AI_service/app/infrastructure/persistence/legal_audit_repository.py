"""legal_admin_audit: append and read only (spec 4.3)."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.models import LegalAdminAudit
from app.modules.ingestion.domain.lifecycle import AUDIT_ACTIONS


def jsonable(value):
    if isinstance(value, date | datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set):
        return [jsonable(item) for item in value]
    return value


async def add_audit(
    session: AsyncSession,
    *,
    actor_id: int,
    actor_roles: tuple[str, ...] | list[str],
    action: str,
    document_id: str,
    version_id: str | None,
    before: dict | None,
    after: dict | None,
    reason: str | None,
) -> None:
    if action not in AUDIT_ACTIONS:
        raise ValueError(f"Unknown audit action: {action}")
    session.add(
        LegalAdminAudit(
            actor_id=actor_id,
            actor_roles=list(actor_roles),
            action=action,
            document_id=document_id,
            version_id=version_id,
            before=None if before is None else jsonable(before),
            after=None if after is None else jsonable(after),
            reason=reason,
        )
    )


def audit_view(entry: LegalAdminAudit) -> dict:
    return {
        "id": entry.id,
        "actor_id": entry.actor_id,
        "actor_roles": list(entry.actor_roles or []),
        "action": entry.action,
        "document_id": entry.document_id,
        "version_id": entry.version_id,
        "before": entry.before,
        "after": entry.after,
        "reason": entry.reason,
        "created_at": entry.created_at,
    }


async def list_audit(session: AsyncSession, *, document_id=None, actor_id=None, action=None,
                     date_from: date | None = None, date_to: date | None = None, offset: int = 0,
                     limit: int = 50) -> tuple[list[dict], int]:
    """Newest first; date_from/date_to are inclusive UTC days."""
    conditions = []
    if document_id:
        conditions.append(LegalAdminAudit.document_id == document_id)
    if actor_id is not None:
        conditions.append(LegalAdminAudit.actor_id == actor_id)
    if action:
        conditions.append(LegalAdminAudit.action == action)
    if date_from:
        conditions.append(LegalAdminAudit.created_at >= datetime.combine(date_from, time.min, tzinfo=UTC))
    if date_to:
        end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC)
        conditions.append(LegalAdminAudit.created_at < end)
    total = await session.scalar(select(func.count()).select_from(LegalAdminAudit).where(*conditions))
    entries = await session.scalars(
        select(LegalAdminAudit).where(*conditions)
        .order_by(LegalAdminAudit.created_at.desc(), LegalAdminAudit.id.desc()).offset(offset).limit(limit)
    )
    return [audit_view(entry) for entry in entries], total
