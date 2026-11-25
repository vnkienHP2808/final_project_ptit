"""Proposed agent actions (spec 2026-11-21-agent-confirmed-actions §3.4–3.5): the agent proposes, the asker confirms,
Java claims the row, writes the ERP and reports the outcome. A row lock makes a claim happen once; a claim Java held
past its lease can be taken again (Java died between claim and report)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import case, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.infrastructure.persistence.models import AgentAction, new_id
from app.modules.tax_qa.domain.actions import OUTCOMES, ActionNotFound, ActionRefused, action_card, target_key

COLUMNS = ("id", "session_id", "turn_id", "message_id", "user_id", "label", "kind", "target", "before", "after",
           "evidence", "status", "expires_at", "claim_token", "claimed_at", "outcome", "applied_at", "undo_until",
           "undone_at", "result_detail")


def as_row(row: AgentAction) -> dict[str, Any]:
    return {key: getattr(row, key) for key in COLUMNS}


class SqlAlchemyAgentActions:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession], settings: Settings) -> None:
        self.session_factory = session_factory
        self.settings = settings

    async def propose(self, draft: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(UTC)
        key = target_key(draft["kind"], draft["target"])
        async with self.session_factory() as session:
            # an open proposal for the same thing in this conversation is replaced (expired ones say so)
            await session.execute(update(AgentAction).where(
                AgentAction.session_id == draft["session_id"], AgentAction.kind == draft["kind"],
                AgentAction.target_key == key, AgentAction.status == "proposed",
            ).values(status=case((AgentAction.expires_at <= now, "expired"), else_="superseded"), updated_at=now))
            row = AgentAction(
                id=new_id(), session_id=draft["session_id"], turn_id=draft["turn_id"], user_id=draft["user_id"],
                label=draft["label"], kind=draft["kind"], target_key=key, target=draft["target"],
                before=draft["before"], after=draft["after"], evidence=draft["evidence"], status="proposed",
                expires_at=now + timedelta(minutes=self.settings.agent_action_ttl_minutes), created_at=now,
                updated_at=now)
            session.add(row)
            await session.flush()
            item = as_row(row)
            await session.commit()
            return item

    async def _owned(self, session: AsyncSession, action_id: str, user_id: int | None) -> AgentAction:
        row = await session.get(AgentAction, action_id, with_for_update=True)
        if row is None or user_id is None or row.user_id != user_id:
            raise ActionNotFound(action_id)
        return row

    async def card(self, action_id: str, user_id: int | None) -> dict[str, Any]:
        async with self.session_factory() as session:
            row = await session.get(AgentAction, action_id)
            if row is None or user_id is None or row.user_id != user_id:
                raise ActionNotFound(action_id)
            return action_card(as_row(row), datetime.now(UTC))

    async def dismiss(self, action_id: str, user_id: int | None) -> dict[str, Any]:
        now = datetime.now(UTC)
        async with self.session_factory() as session:
            row = await self._owned(session, action_id, user_id)
            if row.status != "proposed" or row.expires_at <= now:
                raise ActionRefused("not_open", f"Đề xuất đang ở trạng thái {row.status}")
            row.status, row.updated_at = "dismissed", now
            await session.flush()
            card = action_card(as_row(row), now)
            await session.commit()
            return card

    async def claim(self, action_id: str, user_id: int | None, roles: list[str], op: str) -> dict[str, Any]:
        now = datetime.now(UTC)
        lease = timedelta(seconds=self.settings.agent_action_claim_lease_s)
        async with self.session_factory() as session:
            row = await self._owned(session, action_id, user_id)
            if not set(roles) & set(self.settings.agent_action_roles.get(row.kind, [])):
                raise ActionRefused("role_forbidden", "Tài khoản không có quyền thực hiện thao tác này")
            held = "claimed" if op == "apply" else "undo_claimed"
            retake = row.status == held and row.claimed_at is not None and row.claimed_at <= now - lease
            if not retake and op == "apply":
                if row.status != "proposed":
                    raise ActionRefused("not_open", f"Đề xuất đang ở trạng thái {row.status}")
                if row.expires_at <= now:
                    row.status, row.updated_at = "expired", now
                    await session.commit()
                    raise ActionRefused("expired", "Đề xuất đã hết hạn")
            if not retake and op == "undo":
                if row.status != "applied":
                    raise ActionRefused("not_applied", f"Đề xuất đang ở trạng thái {row.status}")
                if row.undo_until is None or row.undo_until <= now:
                    raise ActionRefused("undo_expired", "Đã quá thời hạn hoàn tác")
            row.status, row.claim_token, row.claimed_at, row.claimed_by = held, new_id(), now, user_id
            row.outcome, row.updated_at = None, now
            await session.flush()
            claim = {"id": row.id, "kind": row.kind, "op": op, "target": row.target, "before": row.before,
                     "after": row.after, "claim_token": row.claim_token}
            await session.commit()
            return claim

    async def report(self, action_id: str, claim_token: str, outcome: str, detail: str | None) -> dict[str, Any]:
        now = datetime.now(UTC)
        op = "apply" if outcome in OUTCOMES["apply"] else "undo"
        async with self.session_factory() as session:
            row = await session.get(AgentAction, action_id, with_for_update=True)
            if row is None:
                raise ActionNotFound(action_id)
            if row.claim_token != claim_token:
                raise ActionRefused("claim_mismatch", "Lượt xác nhận này không còn hiệu lực")
            if row.outcome is not None:
                if row.outcome != outcome:
                    raise ActionRefused("already_reported", "Kết quả đã được ghi")
                return action_card(as_row(row), now)  # the same report again: Java retried
            if row.status != ("claimed" if op == "apply" else "undo_claimed"):
                raise ActionRefused("not_claimed", f"Đề xuất đang ở trạng thái {row.status}")
            row.status, row.outcome, row.result_detail, row.updated_at = OUTCOMES[op][outcome], outcome, detail, now
            if outcome == "applied":
                row.applied_at = now
                row.undo_until = now + timedelta(hours=self.settings.agent_action_undo_hours)
            elif outcome == "undone":
                row.undone_at = now
            await session.flush()
            card = action_card(as_row(row), now)
            await session.commit()
            return card
