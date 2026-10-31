"""Supplemental policies are retained and date-checked in the real ai_test store."""

from datetime import date

import pytest

from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository, as_passage
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation
from app.shared.errors import IncompleteLegalContext

pytestmark = pytest.mark.integration
DAY = date(2031, 7, 1)


async def seed_policy(session_factory, monkeypatch, policy_date, *, amendment=False):
    monkeypatch.setattr(
        "app.infrastructure.persistence.chunk_repository.reviewed_policy_links",
        lambda: [
            {
                "effective_from": "2030-01-01",
                "effective_to": "2033-01-01",
                "seeds": [{"document": "BASE-POLICY-TEST", "path": "Điều 9"}],
                "required": [{"document": "POLICY-TEST", "path": "Điều 1"}],
            }
        ],
    )
    async with session_factory() as db:
        base = LegalDocument(
            document_number="BASE-POLICY-TEST",
            title="Synthetic ordinary rule",
            document_type="luat",
            minio_key="test/base",
            status="active",
        )
        db.add(base)
        await db.flush()
        clause = LegalChunk(
            document_id=base.id,
            structure_path="Điều 9 > Khoản 3",
            level="khoan",
            content="Synthetic ordinary treatment.",
            token_count=8,
            status="active",
        )
        db.add(clause)
        if policy_date:
            policy = LegalDocument(
                document_number="POLICY-TEST",
                title="Synthetic temporary policy",
                document_type="nghi_dinh",
                minio_key="test/policy",
                status="active",
                effective_from=policy_date,
            )
            db.add(policy)
            await db.flush()
            db.add(
                LegalChunk(
                    document_id=policy.id,
                    structure_path="Điều 1 > Khoản 1",
                    level="khoan",
                    content="Synthetic temporary treatment with its conditions.",
                    token_count=10,
                    status="active",
                    effective_from=policy_date,
                )
            )
            if amendment:
                db.add(
                    LegalDocumentRelation(
                        document_id=policy.id,
                        related_document_id=base.id,
                        relation_type="amends",
                        effective_from=policy_date,
                        affected_paths=["Điều 9"],
                    )
                )
                db.add(
                    LegalChunk(
                        document_id=policy.id,
                        structure_path="Điều 20",
                        level="khoan",
                        content="Unrelated transitional material that must not replace the reviewed scope.",
                        token_count=5000,
                        status="active",
                        effective_from=policy_date,
                    )
                )
        await db.commit()
        return as_passage(clause, base)


async def test_required_policy_is_loaded_even_without_similarity_rank_or_amendment_edge(session_factory, monkeypatch):
    base = await seed_policy(session_factory, monkeypatch, date(2030, 1, 1))
    rows = await PgVectorChunkRepository(session_factory).legal_companions([base], DAY)
    assert len(rows) == 1 and rows[0].document_number == "POLICY-TEST" and rows[0].context_role == "policy"


async def test_reviewed_policy_scope_bounds_the_same_document_amendment_edge(session_factory, monkeypatch):
    base = await seed_policy(session_factory, monkeypatch, date(2030, 1, 1), amendment=True)
    rows = await PgVectorChunkRepository(session_factory).legal_companions([base], DAY)
    assert [(row.structure_path, row.context_role) for row in rows] == [("Điều 1 > Khoản 1", "policy")]


@pytest.mark.parametrize("policy_date", [None, date(2032, 1, 1)])
async def test_missing_or_not_yet_effective_required_policy_is_not_silently_ignored(
    session_factory, monkeypatch, policy_date
):
    base = await seed_policy(session_factory, monkeypatch, policy_date)
    with pytest.raises(IncompleteLegalContext, match="supplemental"):
        await PgVectorChunkRepository(session_factory).legal_companions([base], DAY)
