"""Layer-a validity check against real ai_test PostgreSQL (calculator spec 5.1)."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select, update

from app.infrastructure.persistence.calculator_rule_repository import SqlAlchemyRuleSnapshotSource
from app.infrastructure.persistence.models import (
    CalculatorRule,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
    LegalDocumentVersion,
)
from app.modules.calculators.application.service import CitCalculator
from app.modules.ingestion.domain.relations import RelationRequest
from tests.conftest import FakeObjectStorage
from tests.integration.calculator_helpers import seed_cit_rules
from tests.integration.legal_admin_helpers import (
    CLAUSE,
    SWITCH,
    TODAY,
    docx_bytes,
    make_pipeline,
    make_service,
    metadata,
    publish_new,
)
from tests.unit.test_cit_rules import base

pytestmark = pytest.mark.integration


async def compute(session_factory, year=2026):
    return await CitCalculator(SqlAlchemyRuleSnapshotSource(session_factory)).compute(base(), year)


async def problems_by_key(session_factory, year=2026):
    rows = await SqlAlchemyRuleSnapshotSource(session_factory).snapshot("CIT", year)
    return {row.rule_key: row.problems for row in rows}


RULES_113 = {"cit.rate.standard", "cit.rate.tier_15", "cit.rate.tier_17", "cit.revenue_basis.prior_year",
             "cit.formula.taxable_income_times_rate"}
RULES_19 = {"cit.exclusion.related_party"}


def expect(problems, only_113=(), only_19=()):
    return {key: (tuple(only_113) if key in RULES_113 else tuple(only_19)) for key in problems}


async def test_seeded_rules_compute(session_factory):
    await seed_cit_rules(session_factory)
    result = await compute(session_factory)
    assert (result.status, result.amount) == ("computed", Decimal(75_000_000))
    assert result.legal_basis[1].document_number == "113/VBHN-VPQH"


async def test_new_active_version_blocks_the_number(session_factory):
    ids = await seed_cit_rules(session_factory)
    async with session_factory() as session:
        version = LegalDocumentVersion(document_id=ids["doc_113"], version_no=2, minio_key="t/2",
                                       review_status="published")
        session.add(version)
        await session.flush()
        await session.execute(update(LegalDocument).where(LegalDocument.id == ids["doc_113"])
                              .values(active_version_id=version.id))
        await session.commit()
    problems = await problems_by_key(session_factory)
    assert set(problems) == RULES_113 | RULES_19
    assert problems == expect(problems, only_113=("source_version_changed",))
    result = await compute(session_factory)
    assert result.status == "needs_expert" and result.expert_reasons == ["source_version_changed"]
    assert result.rate is None and result.amount is None


async def test_document_end_date_blocks_the_number(session_factory):
    ids = await seed_cit_rules(session_factory)
    async with session_factory() as session:
        await session.execute(update(LegalDocument).where(LegalDocument.id == ids["doc_113"])
                              .values(effective_to=date(2026, 3, 1)))
        await session.commit()
    problems = await problems_by_key(session_factory)
    # Option B shape: the document stays active on the same version, only effective_to is set.
    assert problems == expect(problems, only_113=("source_not_effective",))
    result = await compute(session_factory)
    assert result.status == "needs_expert" and result.expert_reasons == ["source_not_effective"]


async def test_new_incoming_relation_blocks_the_number(session_factory):
    ids = await seed_cit_rules(session_factory)
    async with session_factory() as session:
        other = LegalDocument(document_number="NEW/2026", title="t", document_type="luat", minio_key="t/n",
                              status="active")
        session.add(other)
        await session.flush()
        session.add(LegalDocumentRelation(document_id=other.id, related_document_id=ids["doc_113"],
                                          relation_type="amends"))
        await session.commit()
    problems = await problems_by_key(session_factory)
    assert problems == expect(problems, only_113=("source_relation_added",))
    assert all(problems[key] == () for key in RULES_19)
    result = await compute(session_factory)
    assert result.status == "needs_expert" and result.expert_reasons == ["source_relation_added"]


async def test_rule_needing_reverification_blocks_the_number(session_factory):
    ids = await seed_cit_rules(session_factory)
    async with session_factory() as session:
        await session.execute(update(CalculatorRule).where(CalculatorRule.id == ids["cit.rate.tier_15"])
                              .values(status="needs_reverification"))
        await session.commit()
    problems = await problems_by_key(session_factory)
    assert problems["cit.rate.tier_15"] == ("rule_needs_reverification",)
    assert all(value == () for key, value in problems.items() if key != "cit.rate.tier_15")
    result = await compute(session_factory)
    assert result.status == "needs_expert" and result.expert_reasons == ["rule_needs_reverification"]


async def test_retired_and_out_of_period_rows_are_not_returned(session_factory):
    ids = await seed_cit_rules(session_factory)
    async with session_factory() as session:
        await session.execute(update(CalculatorRule).where(CalculatorRule.id == ids["cit.rate.tier_17"])
                              .values(status="retired"))
        await session.execute(update(CalculatorRule).where(CalculatorRule.id == ids["cit.rate.standard"])
                              .values(period_to=2025))
        await session.commit()
    source = SqlAlchemyRuleSnapshotSource(session_factory)
    returned = {row.rule_key for row in await source.snapshot("CIT", 2026)}
    assert returned == {"cit.rate.tier_15", "cit.revenue_basis.prior_year",
                        "cit.exclusion.related_party", "cit.formula.taxable_income_times_rate"}
    assert "cit.rate.standard" in {row.rule_key for row in await source.snapshot("CIT", 2025)}
    assert await source.snapshot("CIT", 2024) == []


async def test_replacement_published_through_legal_admin_blocks_the_rule(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service, pipeline = make_service(session_factory, storage), make_pipeline(session_factory, storage)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    async with session_factory() as session:
        document = await session.get(LegalDocument, a["document_id"])
        chunk_id = await session.scalar(select(LegalChunk.id).where(
            LegalChunk.document_id == a["document_id"], LegalChunk.status == "active",
            LegalChunk.content.contains(CLAUSE)).limit(1))
        assert chunk_id is not None
        session.add(CalculatorRule(
            rule_key="cit.rate.standard", value=Decimal("0.20"), unit="rate",
            conditions={"revenue_min_exclusive": "50000000000"}, period_from=TODAY.year,
            legal_document_id=document.id, verified_version_id=document.active_version_id, verified_relation_ids=[],
            structure_path="Điều 1", chunk_id=chunk_id, source_quote=CLAUSE, status="active"))
        await session.commit()
    source = SqlAlchemyRuleSnapshotSource(session_factory)
    assert [row.problems for row in await source.snapshot("CIT", TODAY.year)] == [()]
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    rows = await source.snapshot("CIT", TODAY.year)
    assert len(rows) == 1
    assert rows[0].problems == ("source_not_effective", "source_relation_added")
