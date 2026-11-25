"""Calculator rules: the layer-a validity check (calculator spec 5.1) for the calculator, and the reviewer
unit of work (spec 9)."""

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select

from app.infrastructure.persistence.models import (
    CalculatorRule,
    CalculatorRuleAudit,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
)
from app.modules.calculators.application.ports import Actor
from app.modules.calculators.domain.rules import (
    RULE_NEEDS_REVERIFICATION,
    SOURCE_NOT_EFFECTIVE,
    SOURCE_RELATION_ADDED,
    SOURCE_VERSION_CHANGED,
    RuleRow,
)
from app.shared.calculation import LegalBasis


def layer_a_problems(rule: CalculatorRule, document: LegalDocument, chunk: LegalChunk,
                     incoming_relation_ids: set[str], tax_year: int) -> tuple[str, ...]:
    """Spec 5.1, in LAYER_A_CODES order. Pure; also used by the admin list and the drift script."""
    end = date(tax_year, 12, 31)
    problems: list[str] = []
    if rule.status == "needs_reverification":
        problems.append(RULE_NEEDS_REVERIFICATION)
    if document.status != "active" or document.active_version_id != rule.verified_version_id:
        problems.append(SOURCE_VERSION_CHANGED)
    if ((document.effective_to is not None and document.effective_to <= end)
            or chunk.status != "active"
            or (chunk.effective_to is not None and chunk.effective_to <= end)):
        problems.append(SOURCE_NOT_EFFECTIVE)
    if incoming_relation_ids - set(rule.verified_relation_ids or []):
        problems.append(SOURCE_RELATION_ADDED)
    return tuple(problems)


class SqlAlchemyRuleSnapshotSource:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def snapshot(self, tax_type: str, tax_year: int) -> list[RuleRow]:
        async with self.session_factory() as session:
            found = (await session.execute(
                select(CalculatorRule, LegalDocument, LegalChunk)
                .join(LegalDocument, LegalDocument.id == CalculatorRule.legal_document_id)
                .join(LegalChunk, LegalChunk.id == CalculatorRule.chunk_id)
                .where(
                    CalculatorRule.tax_type == tax_type,
                    CalculatorRule.status != "retired",
                    CalculatorRule.period_from <= tax_year,
                    or_(CalculatorRule.period_to.is_(None), CalculatorRule.period_to >= tax_year),
                )
                .order_by(CalculatorRule.rule_key, CalculatorRule.period_from)
            )).all()
            incoming: dict[str, set[str]] = defaultdict(set)
            document_ids = {document.id for _, document, _ in found}
            if document_ids:
                for relation_id, related_id in (await session.execute(
                    select(LegalDocumentRelation.id, LegalDocumentRelation.related_document_id)
                    .where(LegalDocumentRelation.related_document_id.in_(document_ids))
                )).all():
                    incoming[related_id].add(relation_id)
        return [
            RuleRow(
                id=rule.id, rule_key=rule.rule_key, value=rule.value, unit=rule.unit,
                conditions=rule.conditions or {}, period_from=rule.period_from, period_to=rule.period_to,
                basis=LegalBasis(document.id, document.document_number, rule.structure_path, rule.chunk_id,
                                 rule.source_quote),
                problems=layer_a_problems(rule, document, chunk, incoming[document.id], tax_year),
            )
            for rule, document, chunk in found
        ]


# --------------------------------------------------------------------------- reviewer unit of work

RULE_COLUMNS = tuple(column.key for column in CalculatorRule.__table__.columns)
AUDIT_FIELDS = ("id", "actor_id", "actor_roles", "action", "before", "after", "reason", "created_at")


def json_safe(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, list | tuple):
        return [json_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    return value


def rule_snapshot(rule: CalculatorRule) -> dict:
    return {name: json_safe(getattr(rule, name)) for name in RULE_COLUMNS}


class SqlAlchemyCalculatorRulesUnitOfWork:
    """Implements app.modules.calculators.application.ports.CalculatorRulesUnitOfWork."""

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def __aenter__(self):
        self.session = self.session_factory()
        await self.session.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        await self.session.__aexit__(exc_type, exc_value, traceback)

    async def commit(self) -> None:
        await self.session.commit()

    async def lock_key(self, rule_key: str) -> None:
        await self.session.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(f"calculator_rules:{rule_key}"))))

    async def lock_rule(self, rule_id: str) -> dict | None:
        rule_key = await self.session.scalar(select(CalculatorRule.rule_key).where(CalculatorRule.id == rule_id))
        if rule_key is None:
            return None
        await self.lock_key(rule_key)
        # Read again after the lock: a concurrent writer of the same key has committed by now (READ COMMITTED).
        rule = await self.session.scalar(
            select(CalculatorRule).where(CalculatorRule.id == rule_id).with_for_update()
            .execution_options(populate_existing=True))
        return rule_snapshot(rule) if rule is not None else None

    async def document(self, document_id: str) -> dict | None:
        document = await self.session.get(LegalDocument, document_id)
        if document is None:
            return None
        return {"id": document.id, "status": document.status, "active_version_id": document.active_version_id,
                "document_number": document.document_number}

    async def active_chunks(self, version_id: str, structure_path: str) -> list[tuple[str, str]]:
        rows = await self.session.execute(
            select(LegalChunk.id, LegalChunk.content)
            .where(LegalChunk.document_version_id == version_id, LegalChunk.status == "active",
                   LegalChunk.structure_path == structure_path)
            .order_by(LegalChunk.id))
        return [(chunk_id, content) for chunk_id, content in rows]

    async def incoming_relation_ids(self, document_id: str) -> list[str]:
        return list(await self.session.scalars(
            select(LegalDocumentRelation.id).where(LegalDocumentRelation.related_document_id == document_id)
            .order_by(LegalDocumentRelation.id)))

    async def rules_for_key(self, rule_key: str) -> list[dict]:
        rules = await self.session.scalars(
            select(CalculatorRule).where(CalculatorRule.rule_key == rule_key, CalculatorRule.status != "retired")
            .order_by(CalculatorRule.period_from).execution_options(populate_existing=True))
        return [rule_snapshot(rule) for rule in rules]

    async def add_rule(self, fields: dict) -> dict:
        rule = CalculatorRule(**fields)
        self.session.add(rule)
        await self.session.flush()
        return rule_snapshot(rule)

    async def update_rule(self, rule_id: str, changes: dict) -> dict:
        rule = await self.session.get(CalculatorRule, rule_id)
        for name, value in changes.items():
            setattr(rule, name, value)
        await self.session.flush()
        return rule_snapshot(rule)

    async def add_audit(self, actor: Actor, action: str, rule_id: str, before: dict | None, after: dict | None,
                        reason: str | None) -> None:
        self.session.add(CalculatorRuleAudit(actor_id=actor.user_id, actor_roles=list(actor.roles), action=action,
                                             rule_id=rule_id, before=before, after=after, reason=reason))
        await self.session.flush()

    async def rule_view(self, rule_id: str, year: int) -> dict | None:
        rule = await self.session.get(CalculatorRule, rule_id)
        return (await self._views([rule], year))[0] if rule is not None else None

    async def rule_detail(self, rule_id: str, year: int) -> dict | None:
        view = await self.rule_view(rule_id, year)
        if view is None:
            return None
        chunk = await self.session.get(LegalChunk, view["chunk_id"])
        audit = await self.session.scalars(
            select(CalculatorRuleAudit).where(CalculatorRuleAudit.rule_id == rule_id)
            .order_by(CalculatorRuleAudit.created_at, CalculatorRuleAudit.id))
        return {**view, "chunk_content": chunk.content if chunk is not None else None,
                "audit": [{name: json_safe(getattr(entry, name)) for name in AUDIT_FIELDS} for entry in audit]}

    async def list_rules(self, status: str | None, period: int | None, year: int) -> list[dict]:
        query = select(CalculatorRule).order_by(CalculatorRule.rule_key, CalculatorRule.period_from)
        if status is not None:
            query = query.where(CalculatorRule.status == status)
        if period is not None:
            query = query.where(CalculatorRule.period_from <= period,
                                or_(CalculatorRule.period_to.is_(None), CalculatorRule.period_to >= period))
        return await self._views(list(await self.session.scalars(query)), year)

    async def _views(self, rules: list[CalculatorRule], year: int) -> list[dict]:
        if not rules:
            return []
        document_ids = {rule.legal_document_id for rule in rules}
        documents = {d.id: d for d in await self.session.scalars(
            select(LegalDocument).where(LegalDocument.id.in_(document_ids)))}
        chunks = {c.id: c for c in await self.session.scalars(
            select(LegalChunk).where(LegalChunk.id.in_({rule.chunk_id for rule in rules})))}
        incoming: dict[str, set[str]] = defaultdict(set)
        for relation_id, related_id in (await self.session.execute(
            select(LegalDocumentRelation.id, LegalDocumentRelation.related_document_id)
            .where(LegalDocumentRelation.related_document_id.in_(document_ids))
        )).all():
            incoming[related_id].add(relation_id)
        views = []
        for rule in rules:
            document = documents[rule.legal_document_id]
            problems = layer_a_problems(rule, document, chunks[rule.chunk_id], incoming[document.id], year)
            views.append({**rule_snapshot(rule), "document_number": document.document_number,
                          "validity": {"ok": not problems, "problems": list(problems)}})
        return views
