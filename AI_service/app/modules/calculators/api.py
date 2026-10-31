"""Reviewer endpoints for calculator rules (calculator spec 9): reads legal_read, writes legal_write."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.auth import Principal, require_internal_jwt, require_policy
from app.bootstrap import get_calculator_rules_service
from app.entrypoints.schemas import (
    CalculatorRuleConfirm,
    CalculatorRuleCreate,
    CalculatorRuleDetail,
    CalculatorRuleList,
    CalculatorRuleOut,
    ReasonRequest,
    RuleStatus,
)
from app.modules.calculators.application.ports import Actor
from app.modules.calculators.application.rules_admin import CalculatorRulesService, RuleCreate

router = APIRouter(prefix="/ai/calculators/rules", tags=["calculators"])
READ = [Depends(require_policy("legal_read"))]
WRITE = [Depends(require_policy("legal_write"))]


def actor(principal: Principal) -> Actor:
    return Actor(principal.user_ref, principal.roles)  # legal_write is user-only: user_ref is set


@router.get("", response_model=CalculatorRuleList, dependencies=READ)
async def list_rules(
    status: RuleStatus | None = None,
    period: int | None = Query(None, ge=2000, le=2100, description="Tax year the rule must cover"),
    service: CalculatorRulesService = Depends(get_calculator_rules_service),
) -> dict:
    return {"items": await service.list_rules(status, period)}


@router.get("/{rule_id}", response_model=CalculatorRuleDetail, dependencies=READ)
async def rule_detail(rule_id: UUID, service: CalculatorRulesService = Depends(get_calculator_rules_service)) -> dict:
    return await service.rule(str(rule_id))


@router.post("", response_model=CalculatorRuleOut, status_code=201, dependencies=WRITE)
async def create_rule(
    body: CalculatorRuleCreate,
    principal: Principal = Depends(require_internal_jwt),
    service: CalculatorRulesService = Depends(get_calculator_rules_service),
) -> dict:
    payload = RuleCreate(
        rule_key=body.rule_key, value=body.value, unit=body.unit, conditions=body.conditions,
        period_from=body.period_from, period_to=body.period_to, legal_document_id=str(body.legal_document_id),
        structure_path=body.structure_path, source_quote=body.source_quote, reason=body.reason,
        supersedes_rule_id=str(body.supersedes_rule_id) if body.supersedes_rule_id else None,
    )
    return await service.create(actor(principal), payload)


@router.post("/{rule_id}/confirm", response_model=CalculatorRuleOut, dependencies=WRITE)
async def confirm_rule(
    rule_id: UUID,
    body: CalculatorRuleConfirm,
    principal: Principal = Depends(require_internal_jwt),
    service: CalculatorRulesService = Depends(get_calculator_rules_service),
) -> dict:
    return await service.confirm(actor(principal), str(rule_id), body.expected_updated_at, body.reason)


@router.post("/{rule_id}/retire", response_model=CalculatorRuleOut, dependencies=WRITE)
async def retire_rule(
    rule_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: CalculatorRulesService = Depends(get_calculator_rules_service),
) -> dict:
    return await service.retire(actor(principal), str(rule_id), body.reason)


@router.post("/{rule_id}/flag", response_model=CalculatorRuleOut, dependencies=WRITE)
async def flag_rule(
    rule_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: CalculatorRulesService = Depends(get_calculator_rules_service),
) -> dict:
    return await service.flag(actor(principal), str(rule_id), body.reason)
