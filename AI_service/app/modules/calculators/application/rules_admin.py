"""Reviewer use cases on calculator rules (calculator spec 9 and 5.3): every write locks its rule_key and audits."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from app.modules.calculators.application.ports import Actor, CalculatorRulesUnitOfWork
from app.modules.calculators.domain.conditions import CitConditions, validate_conditions
from app.modules.calculators.domain.rules import RATE_PREFIX, STANDARD
from app.shared.errors import ApplicationError, Conflict, InvalidInput, NotFound
from app.shared.money import amounts_in_text, normalize_space, rates_in_text

TAX_TYPE = "CIT"


@dataclass(frozen=True)
class RuleCreate:
    rule_key: str
    value: Decimal | None
    unit: str
    conditions: dict
    period_from: int
    period_to: int | None
    legal_document_id: str
    structure_path: str
    source_quote: str
    reason: str
    supersedes_rule_id: str | None = None


def overlaps(row: dict, period_from: int, period_to: int | None) -> bool:
    row_to = row["period_to"]
    return (period_to is None or row["period_from"] <= period_to) and (row_to is None or period_from <= row_to)


def pick_quote_chunks(chunks: list[tuple[str, str]], quote: str) -> list[str]:
    """Ids of the (id, content) chunks whose text contains the quote after whitespace normalisation (spec 5.3)."""
    needle = normalize_space(quote)
    return [chunk_id for chunk_id, content in chunks if needle and needle in normalize_space(content)]


def conflicting_rows(rows: list[dict], rule_key: str, period_from: int, period_to: int | None,
                     supersedes_rule_id: str | None) -> tuple[list[dict], dict | None]:
    """(rows that block a new row of that key and period, the one row it would supersede).

    A row overlapping the period blocks it unless it is `supersedes_rule_id` and starts before `period_from`
    (then it is closed at period_from - 1); at most one row can be superseded.
    """
    blockers: list[dict] = []
    superseded = None
    for row in rows:
        if not overlaps(row, period_from, period_to):
            continue
        if superseded is None and row["id"] == supersedes_rule_id and row["period_from"] < period_from:
            superseded = row
            continue
        blockers.append(row)
    return blockers, superseded


def check_value_against_quote(rule_key: str, value: Decimal | None, unit: str, conditions: CitConditions,
                              source_quote: str) -> None:
    """Raise ValueError unless the value, unit and tier thresholds fit the key and are stated by the row's own quote.

    A `cit.rate.*` key has unit rate and 0 < value < 1, with that rate written in the quote ("20%" for 0.20);
    every other CIT key has unit none and no value; a tier's revenue_max and revenue_min_exclusive are amounts
    of the quote ("03 tỷ đồng"). Shared by CalculatorRulesService.create and the seed's dry pass.
    """
    if rule_key.startswith(RATE_PREFIX):
        if unit != "rate":
            raise ValueError(f"{rule_key} needs unit rate")
        if value is None or not Decimal(0) < value < Decimal(1):
            raise ValueError(f"{rule_key} needs a value between 0 and 1 (0.20 for 20%)")
        if value not in rates_in_text(source_quote):
            raise ValueError(f"{rule_key}: the rate {value} is not stated in source_quote")
    else:
        if unit != "none":
            raise ValueError(f"{rule_key} needs unit none")
        if value is not None:
            raise ValueError(f"{rule_key} takes no value")
    stated = {amount.value for amount in amounts_in_text(source_quote)}
    # the standard rate's bound is not in its own clause (it says only "20%"): evaluate_cit checks it against the
    # top tier's revenue_max at compute time
    for name in () if rule_key == STANDARD else ("revenue_max", "revenue_min_exclusive"):
        threshold = getattr(conditions, name)
        if threshold is not None and threshold not in stated:
            raise ValueError(f"{rule_key}: {name} {threshold} is not an amount stated in source_quote")


def current_year() -> int:
    return date.today().year


class CalculatorRulesService:
    def __init__(self, uow_factory) -> None:
        self.uow_factory = uow_factory

    # ------------------------------------------------------------------ reads

    async def list_rules(self, status: str | None, period: int | None) -> list[dict]:
        async with self.uow_factory() as uow:
            return await uow.list_rules(status, period, period or current_year())

    async def rule(self, rule_id: str) -> dict:
        async with self.uow_factory() as uow:
            detail = await uow.rule_detail(rule_id, current_year())
        if detail is None:
            raise NotFound("Calculator rule not found")
        return detail

    # ------------------------------------------------------------------ writes

    async def create(self, actor: Actor, payload: RuleCreate) -> dict:
        try:
            conditions = validate_conditions(payload.rule_key, payload.conditions)
        except ValueError as exc:
            raise InvalidInput(f"conditions: {exc}", code="invalid_input") from exc
        if payload.period_to is not None and payload.period_to < payload.period_from:
            raise InvalidInput("period_to must not be before period_from", code="invalid_input")
        async with self.uow_factory() as uow:
            await uow.lock_key(payload.rule_key)
            document = await uow.document(payload.legal_document_id)
            if document is None or document["status"] != "active" or not document["active_version_id"]:
                raise InvalidInput(f"Legal document {payload.legal_document_id} is not active", code="invalid_input")
            version_id = document["active_version_id"]
            chunk_id = await self._match_quote(uow, version_id, payload.structure_path, payload.source_quote,
                                               InvalidInput)
            # after the quote match, so a quote absent from the text stays quote_not_found
            try:
                check_value_against_quote(payload.rule_key, payload.value, payload.unit, conditions,
                                          payload.source_quote)
            except ValueError as exc:
                raise InvalidInput(str(exc), code="invalid_input") from exc
            superseded = self._superseded(await uow.rules_for_key(payload.rule_key), payload)
            before = after = None
            if superseded is not None:
                closed = await uow.update_rule(superseded["id"], {"period_to": payload.period_from - 1})
                before, after = {"superseded": superseded}, {"superseded": closed}
            now = datetime.now(UTC)
            row = await uow.add_rule({
                "tax_type": TAX_TYPE, "rule_key": payload.rule_key, "value": payload.value, "unit": payload.unit,
                "conditions": conditions.model_dump(mode="json", exclude_defaults=True),
                "period_from": payload.period_from, "period_to": payload.period_to,
                "legal_document_id": payload.legal_document_id, "verified_version_id": version_id,
                "verified_relation_ids": await uow.incoming_relation_ids(payload.legal_document_id),
                "structure_path": payload.structure_path, "chunk_id": chunk_id, "source_quote": payload.source_quote,
                "status": "active", "verified_by": actor.user_id, "verified_at": now, "created_by": actor.user_id,
            })
            if after is not None:
                after = {"rule": row, **after}
            await uow.add_audit(actor, "create", row["id"], before, after if after is not None else row,
                                payload.reason)
            view = await uow.rule_view(row["id"], current_year())
            await uow.commit()
        return view

    async def confirm(self, actor: Actor, rule_id: str, expected_updated_at: datetime, reason: str | None) -> dict:
        async with self.uow_factory() as uow:
            row = await self._writable(uow, rule_id)
            if datetime.fromisoformat(row["updated_at"]) != expected_updated_at:
                raise Conflict("The rule changed since it was read", code="stale_rule")
            document = await uow.document(row["legal_document_id"])
            version_id = document["active_version_id"] if document and document["status"] == "active" else None
            chunk_id = await self._match_quote(uow, version_id, row["structure_path"], row["source_quote"], Conflict)
            after = await uow.update_rule(rule_id, {
                "chunk_id": chunk_id, "verified_version_id": version_id,
                "verified_relation_ids": await uow.incoming_relation_ids(row["legal_document_id"]),
                "verified_by": actor.user_id, "verified_at": datetime.now(UTC),
                "status": "active", "review_reason": None,
            })
            return await self._finish(uow, actor, "confirm", row, after, reason)

    async def retire(self, actor: Actor, rule_id: str, reason: str) -> dict:
        return await self._set_status(actor, rule_id, "retire", "retired", reason)

    async def flag(self, actor: Actor, rule_id: str, reason: str) -> dict:
        return await self._set_status(actor, rule_id, "flag", "needs_reverification", reason)

    # ------------------------------------------------------------------ helpers

    async def _set_status(self, actor: Actor, rule_id: str, action: str, status: str, reason: str) -> dict:
        async with self.uow_factory() as uow:
            row = await self._writable(uow, rule_id)
            after = await uow.update_rule(rule_id, {"status": status, "review_reason": reason})
            return await self._finish(uow, actor, action, row, after, reason)

    @staticmethod
    async def _writable(uow: CalculatorRulesUnitOfWork, rule_id: str) -> dict:
        row = await uow.lock_rule(rule_id)
        if row is None:
            raise NotFound("Calculator rule not found")
        if row["status"] == "retired":
            raise Conflict("The rule is retired", code="invalid_state")
        return row

    @staticmethod
    async def _finish(uow: CalculatorRulesUnitOfWork, actor: Actor, action: str, before: dict, after: dict,
                      reason: str | None) -> dict:
        await uow.add_audit(actor, action, before["id"], before, after, reason)
        view = await uow.rule_view(before["id"], current_year())
        await uow.commit()
        return view

    @staticmethod
    def _superseded(rows: list[dict], payload: RuleCreate) -> dict | None:
        blockers, superseded = conflicting_rows(rows, payload.rule_key, payload.period_from, payload.period_to,
                                                payload.supersedes_rule_id)
        if blockers:
            raise Conflict(f"Rule {blockers[0]['id']} of {payload.rule_key} already covers part of that period",
                           code="rule_overlap")
        return superseded

    @staticmethod
    async def _match_quote(uow: CalculatorRulesUnitOfWork, version_id: str | None, structure_path: str, quote: str,
                           not_found: type[ApplicationError]) -> str:
        """The single active chunk of the active version at that path whose text contains the quote (spec 5.3)."""
        chunks = await uow.active_chunks(version_id, structure_path) if version_id else []
        matches = pick_quote_chunks(chunks, quote)
        if not matches:
            raise not_found("source_quote is not in an active chunk of the active version at that structure_path",
                            code="quote_not_found")
        if len(matches) > 1:
            raise Conflict("source_quote matches more than one chunk", code="quote_ambiguous")
        return matches[0]
