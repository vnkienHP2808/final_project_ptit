"""Seeds the CIT calculator rules from app/data/calculator_rules.cit.v1.json through the reviewer service.

Every spec is checked first (dry pass); nothing is written unless each spec is either already seeded (skip) or
creatable. A rule that differs from the seed was changed through the API: edit it there, not here.
Exit code 0 on success, 1 when the seed stops. `--dry-run` prints the plan only. Prints no connection URL.
Run: python scripts/seed_calculator_rules.py [--dry-run] [path]
"""

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.infrastructure.persistence.calculator_rule_repository import (  # noqa: E402
    SqlAlchemyCalculatorRulesUnitOfWork,
)
from app.infrastructure.persistence.models import LegalDocument  # noqa: E402
from app.modules.calculators.application.ports import Actor  # noqa: E402
from app.modules.calculators.application.rules_admin import (  # noqa: E402
    CalculatorRulesService,
    RuleCreate,
    check_value_against_quote,
    conflicting_rows,
    pick_quote_chunks,
)
from app.modules.calculators.domain.conditions import validate_conditions  # noqa: E402
from app.shared.errors import ApplicationError  # noqa: E402

DEFAULT_PATH = ROOT / "app" / "data" / "calculator_rules.cit.v1.json"
SEED_ACTOR = Actor(0, ("system:seed",))
SEED_REASON = "seed calculator_rules.cit.v1.json"
UNITS = {"rate", "vnd", "none"}
COMPARED = ("value", "unit", "conditions", "legal_document_id", "structure_path", "source_quote")


@dataclass
class SeedReport:
    created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    message: str = ""
    dry_run: bool = False

    @property
    def exit_code(self) -> int:
        return 1 if self.message else 0


def _value(raw) -> Decimal | None:
    return Decimal(raw) if raw is not None else None


async def _plan(
    uow: SqlAlchemyCalculatorRulesUnitOfWork, specs: list[dict]
) -> tuple[list[tuple[dict, str]], list[str], str]:
    """(creates as (spec, document id), skipped rule keys, stop message) without writing anything.

    Uses the same helpers as `CalculatorRulesService.create` (value/unit/threshold check against the quote, quote
    match, period overlap), against the stored
    rows of the key and the creates already planned from this file.
    """
    creates: list[tuple[dict, str]] = []
    skipped: list[str] = []
    planned: dict[str, list[dict]] = {}
    for spec in specs:
        key, year = spec["rule_key"], spec["period_from"]
        if spec["unit"] not in UNITS:
            return [], [], f"{key}: unit {spec['unit']!r} is not one of {sorted(UNITS)}"
        documents = list(await uow.session.scalars(
            select(LegalDocument).where(LegalDocument.document_number == spec["document_number"],
                                        LegalDocument.status == "active")))
        if len(documents) != 1 or not documents[0].active_version_id:
            return [], [], (f"{key}: expected exactly one active document {spec['document_number']} with an active "
                            f"version, found {len(documents)}")
        document = documents[0]
        try:
            validated = validate_conditions(key, spec["conditions"])
        except ValueError as exc:
            return [], [], f"{key}: invalid conditions: {exc}"
        conditions = validated.model_dump(mode="json", exclude_defaults=True)
        try:
            check_value_against_quote(key, _value(spec["value"]), spec["unit"], validated, spec["source_quote"])
        except ValueError as exc:
            return [], [], f"{key} invalid_input: {exc}"
        stored = await uow.rules_for_key(key)
        existing = next((row for row in stored if row["period_from"] == year), None)
        if existing is not None:
            wanted = {"value": _value(spec["value"]), "unit": spec["unit"], "conditions": conditions,
                      "legal_document_id": document.id, "structure_path": spec["structure_path"],
                      "source_quote": spec["source_quote"]}
            actual = {**existing, "value": _value(existing["value"])}
            if any(actual[name] != wanted[name] for name in COMPARED):
                return [], [], f"{key} (from {year}) was changed through the API; edit via the API, not the seed"
            skipped.append(key)
            continue
        blockers, _ = conflicting_rows(stored + planned.get(key, []), key, year, spec.get("period_to"), None)
        if blockers:
            return [], [], (f"{key} (from {year}): overlaps another rule of the same key "
                            f"(from {blockers[0]['period_from']}); rule_overlap")
        chunks = await uow.active_chunks(document.active_version_id, spec["structure_path"])
        matches = pick_quote_chunks(chunks, spec["source_quote"])
        if len(matches) != 1:
            return [], [], (f"{key}: source_quote matches {len(matches)} active chunks at "
                            f"{spec['document_number']} / {spec['structure_path']} (expected 1)")
        planned.setdefault(key, []).append({"id": f"planned:{key}:{year}", "period_from": year,
                                            "period_to": spec.get("period_to")})
        creates.append((spec, document.id))
    return creates, skipped, ""


async def seed(session_factory, path: Path, *, dry_run: bool = False) -> SeedReport:
    """Seeds the file; stops before any write when a spec would fail.

    A concurrent change between the dry pass and the creates can still give a partial run; a rerun recovers
    (rules already created are skipped).
    """
    specs = json.loads(Path(path).read_text(encoding="utf-8"))["rules"]
    async with SqlAlchemyCalculatorRulesUnitOfWork(session_factory) as uow:
        creates, skipped, message = await _plan(uow, specs)
        await uow.session.rollback()
    report = SeedReport(skipped=skipped, message=message, dry_run=dry_run)
    if message or dry_run:
        report.created = [spec["rule_key"] for spec, _ in creates]
        return report
    service = CalculatorRulesService(lambda: SqlAlchemyCalculatorRulesUnitOfWork(session_factory))
    for spec, document_id in creates:
        try:
            await service.create(SEED_ACTOR, RuleCreate(
                rule_key=spec["rule_key"], value=_value(spec["value"]), unit=spec["unit"],
                conditions=spec["conditions"], period_from=spec["period_from"], period_to=spec.get("period_to"),
                legal_document_id=document_id, structure_path=spec["structure_path"],
                source_quote=spec["source_quote"], reason=SEED_REASON))
        except ApplicationError as exc:
            report.message = (f"{spec['rule_key']} {exc.code}: {exc}; partial: {len(report.created)} created, "
                              "rerun is safe (idempotent)")
            return report
        report.created.append(spec["rule_key"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from app.infrastructure.persistence.database import get_session_factory

    try:
        report = asyncio.run(seed(get_session_factory(), args.path, dry_run=args.dry_run))
    except SQLAlchemyError as exc:
        print(f"STOP: database error ({type(exc).__name__}); a rerun is safe")
        return 1
    verb = "would create" if args.dry_run else "created"
    for key in report.created:
        print(f"{verb}: {key}")
    for key in report.skipped:
        print(f"skipped (already seeded): {key}")
    if report.message:
        print(f"STOP: {report.message}")
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
