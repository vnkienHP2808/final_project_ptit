"""Luồng 2 storage on Postgres (spec 2026-11-19-tax-alert-scan §3.3, §3.5): de-duplication, stale, feedback."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.infrastructure.persistence.alert_repository import SqlAlchemyAlertStore
from app.infrastructure.persistence.models import (
    AlertFeedback,
    LegalChunk,
    LegalDocument,
    LegalDocumentVersion,
    TaxAlert,
    TaxAlertCitation,
    TaxRule,
)
from app.modules.tax_alert.application.ports import AlertNotOpen

T0 = datetime(2026, 11, 1, 8, 0, tzinfo=UTC)


def finding(pid, fp, rate=Decimal(5), basis=()):
    return {"product": {"id": pid, "name": f"SP {pid}", "category": "Nước", "tax_category_id": 10,
                        "rate": Decimal(10), "treatment": "TAXABLE", "updated_at": T0},
            "source": "llm", "rule_code": None, "confidence": 0.8, "severity": "high", "suggested_rate": rate,
            "suggested_treatment": "TAXABLE", "legal_basis": list(basis), "reasoning": "r",
            "on_date": "2026-11-19", "fingerprint": fp}


async def test_a_scan_creates_then_sees_again_then_marks_stale(session_factory):
    store = SqlAlchemyAlertStore(session_factory)
    first = await store.save_scan(None, [1, 2], [finding(1, "f1"), finding(2, "f2")])
    assert first == {"alerts_created": 2, "alerts_updated": 0, "alerts_stale": 0}
    # product 1 is raised again with the same input, product 2 is not (fixed), product 3 was not decided
    again = {**finding(1, "f1"), "confidence": None, "severity": "low"}  # rules of 21/12: severity, no confidence
    second = await store.save_scan(None, [1, 2], [again])
    assert second == {"alerts_created": 0, "alerts_updated": 1, "alerts_stale": 1}
    items, total = await store.list_alerts("open", None, None, 0, 10)
    assert total == 1 and items[0]["product_id"] == 1 and items[0]["suggested_rate"] == 5.0
    assert (items[0]["severity"], items[0]["confidence"]) == ("low", None)
    # a product left out of decided_ids (failed batch) keeps its open alert
    assert (await store.save_scan(None, [], []))["alerts_stale"] == 0
    assert (await store.list_alerts("open", None, None, 0, 10))[1] == 1


async def test_citations_are_kept_when_the_passage_is_known(session_factory):
    store = SqlAlchemyAlertStore(session_factory)
    await store.save_scan(None, [1], [finding(1, "f1", basis=[{"label": "C1", "chunk_id": None, "quote": "q"}])])
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(TaxAlertCitation)) == 0
        alert_id = await session.scalar(select(TaxAlert.id))
    detail = await store.get_alert(alert_id)
    assert detail["citations"] == [] and detail["legal_basis"][0]["quote"] == "q"


async def test_a_clause_quoted_twice_is_stored_once_and_the_scan_still_saves(session_factory):
    async with session_factory() as session:
        document = LegalDocument(document_number="1/2026/TT-TEST", title="VB", document_type="thong_tu",
                                 minio_key="test/1", status="active")
        session.add(document)
        await session.flush()
        version = LegalDocumentVersion(document_id=document.id, version_no=1, minio_key="test/1/1",
                                       review_status="published")
        session.add(version)
        await session.flush()
        chunk = LegalChunk(document_id=document.id, document_version_id=version.id, structure_path="Điều 1",
                           content="nội dung", token_count=3, level="khoan", status="active")
        session.add(chunk)
        await session.commit()
    basis = [{"label": "Đ1", "chunk_id": chunk.id, "quote": "a"}, {"label": "Đ1", "chunk_id": chunk.id, "quote": "b"}]
    store = SqlAlchemyAlertStore(session_factory)
    saved = await store.save_scan(None, [1, 2], [finding(1, "f1", basis=basis), finding(2, "f2", basis=basis)])
    assert saved["alerts_created"] == 2
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(TaxAlertCitation)) == 2
        alert_id = await session.scalar(select(TaxAlert.id).where(TaxAlert.product_id == 1))
    detail = await store.get_alert(alert_id)
    assert detail["citations"] == [{"chunk_id": chunk.id, "quote": "a"}] and len(detail["legal_basis"]) == 2


async def test_feedback_closes_the_alert_once_and_is_read_back_by_product(session_factory):
    store = SqlAlchemyAlertStore(session_factory)
    await store.save_scan(None, [1], [finding(1, "f1")])
    alert_id = (await store.list_alerts("open", None, None, 0, 10))[0][0]["id"]
    resolved = await store.resolve(alert_id, "confirm", None, None, 7, 5)
    assert resolved["status"] == "confirmed" and resolved["suggested_tax_category_id"] == 5
    with pytest.raises(AlertNotOpen):
        await store.resolve(alert_id, "dismiss", None, "x", 7, None)
    feedback = await store.latest_feedback([1, 2])
    assert list(feedback) == [1] and feedback[1].action == "confirm" and feedback[1].product_updated_at == T0
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(AlertFeedback)) == 1
    # after the answer the same input may be raised again as a new alert (the unique index covers open ones only)
    assert (await store.save_scan(None, [1], [finding(1, "f1")]))["alerts_created"] == 1


async def test_category_mappings_in_force_on_the_date(session_factory):
    async with session_factory() as session:
        session.add_all([
            TaxRule(rule_type="category_mapping", category_id=3, allowed_rates=[5.0], is_active=True, priority=1),
            TaxRule(rule_type="category_mapping", category_id=4, allowed_rates=[8.0], is_active=True, priority=1,
                    effective_from=date(2025, 7, 1), effective_to=date(2026, 1, 1)),
            TaxRule(rule_type="category_mapping", category_id=5, allowed_rates=[10.0], is_active=False, priority=1),
        ])
        await session.commit()
    mappings = await SqlAlchemyAlertStore(session_factory).category_mappings(date(2026, 11, 19))
    assert [(m["category_id"], m["allowed_rates"]) for m in mappings] == [(3, [5.0])]
