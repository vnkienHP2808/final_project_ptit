"""Proposed agent actions (spec 2026-11-21-agent-confirmed-actions §3.5). The owner reads and dismisses a card
through the Java proxy; claim and result are called by Java's own controller only (its proxy refuses them)."""

from uuid import UUID

from fastapi import APIRouter, Depends

from app.auth import Principal, require_policy
from app.bootstrap import get_agent_actions
from app.entrypoints.schemas import ActionCard, ActionClaim, ActionClaimBody, ActionResultBody
from app.infrastructure.persistence.agent_action_repository import SqlAlchemyAgentActions
from app.modules.tax_qa.domain.actions import ActionNotFound, ActionRefused
from app.shared.errors import AccessDenied, ApplicationError, Conflict, NotFound

router = APIRouter(prefix="/ai/actions", tags=["actions"])
OWNER_POLICY = Depends(require_policy("chat"))
JAVA_POLICY = Depends(require_policy("actions"))


def translated(exc: Exception) -> ApplicationError:
    if isinstance(exc, ActionNotFound):
        return NotFound("Action not found")
    if exc.code == "role_forbidden":
        return AccessDenied(str(exc), code=exc.code)
    return Conflict(str(exc), code=exc.code)


@router.get("/{action_id}", response_model=ActionCard)
async def get_action(action_id: UUID, principal: Principal = OWNER_POLICY,
                     store: SqlAlchemyAgentActions = Depends(get_agent_actions)) -> dict:
    try:
        return await store.card(str(action_id), principal.user_ref)
    except (ActionNotFound, ActionRefused) as exc:
        raise translated(exc) from None


@router.post("/{action_id}/dismiss", response_model=ActionCard)
async def dismiss_action(action_id: UUID, principal: Principal = OWNER_POLICY,
                         store: SqlAlchemyAgentActions = Depends(get_agent_actions)) -> dict:
    try:
        return await store.dismiss(str(action_id), principal.user_ref)
    except (ActionNotFound, ActionRefused) as exc:
        raise translated(exc) from None


@router.post("/{action_id}/claim", response_model=ActionClaim)
async def claim_action(action_id: UUID, body: ActionClaimBody,
                       principal: Principal = JAVA_POLICY,
                       store: SqlAlchemyAgentActions = Depends(get_agent_actions)) -> dict:
    try:
        return await store.claim(str(action_id), principal.user_ref, list(principal.roles), body.op)
    except (ActionNotFound, ActionRefused) as exc:
        raise translated(exc) from None


@router.post("/{action_id}/result", response_model=ActionCard)
async def report_action(action_id: UUID, body: ActionResultBody,
                        principal: Principal = JAVA_POLICY,
                        store: SqlAlchemyAgentActions = Depends(get_agent_actions)) -> dict:
    try:
        return await store.report(str(action_id), str(body.claim_token), body.outcome, body.detail)
    except (ActionNotFound, ActionRefused) as exc:
        raise translated(exc) from None
