"""Exercise the date-aware legal closure on real ai_test PostgreSQL only."""

from datetime import date

import pytest

from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository, as_passage
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation
from app.shared.errors import IncompleteLegalContext

pytestmark = pytest.mark.integration
WHEN = date(2031, 7, 1)


async def seed(session_factory, *, effective=WHEN, missing=False, relation_type="amends", affected=None):
    async with session_factory() as session:
        old = LegalDocument(
            document_number="BASE-SYNTHETIC",
            title="Synthetic base",
            document_type="luat",
            minio_key="test/base",
            status="active",
            effective_from=date(2030, 1, 1),
        )
        new = LegalDocument(
            document_number="AMEND-SYNTHETIC",
            title="Synthetic amendment",
            document_type="luat",
            minio_key="test/new",
            status="active",
            effective_from=effective,
        )
        session.add_all([old, new])
        await session.flush()
        base = LegalChunk(
            document_id=old.id,
            structure_path="Điều 8 > Khoản 1",
            content="Mức cũ là 23 đơn vị.",
            token_count=20,
            level="khoan",
            status="active",
        )
        session.add_all(
            [
                base,
                LegalDocumentRelation(
                    document_id=new.id,
                    related_document_id=old.id,
                    relation_type=relation_type,
                    effective_from=effective,
                    affected_paths=affected or [],
                ),
            ]
        )
        if not missing:
            for index, (path, content) in enumerate(
                [
                    ("Điều 1 > Khoản 1", "Điều 1. Sửa đổi\n1. Sửa đổi Điều 8 như sau:\nMức mới là 37 đơn vị."),
                    ("Điều 1 > Khoản 2", "Điều 1. Sửa đổi\n2. Sửa đổi Điều 99 như sau:\nQuy định không liên quan."),
                    ("Điều 2", "Điều 2. Điều khoản chuyển tiếp\nHồ sơ cũ tiếp tục xử lý theo điều kiện chuyển tiếp."),
                ]
            ):
                session.add(
                    LegalChunk(
                        document_id=new.id,
                        structure_path=path,
                        content=content,
                        token_count=30,
                        level="khoan",
                        status="active",
                        order_no=index,
                    )
                )
        await session.commit()
        return as_passage(base, old), new.id


async def test_joins_amendments_and_transition_without_embedding_or_affected_path_metadata(session_factory):
    base, _ = await seed(session_factory)
    passages = await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN)
    assert [c.structure_path for c in passages] == ["Điều 1 > Khoản 1", "Điều 2"]
    assert all(c.context_role == "amendment" and c.amends_document_number == "BASE-SYNTHETIC" for c in passages)
    assert all(c.effective_from == WHEN.isoformat() for c in passages)


async def test_does_not_apply_future_amendment(session_factory):
    base, _ = await seed(session_factory, effective=date(2032, 1, 1))
    assert await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN) == []


async def test_missing_companion_text_fails_closed(session_factory):
    base, _ = await seed(session_factory, missing=True)
    with pytest.raises(IncompleteLegalContext, match="missing"):
        await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN)


async def test_explicit_disjoint_affected_path_can_exclude_an_amendment(session_factory):
    base, _ = await seed(session_factory, affected=["Điều 99"])
    assert await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN) == []


async def test_scope_includes_sibling_clause_that_optional_parent_expansion_may_expose(session_factory):
    base, _ = await seed(session_factory, affected=["Điều 8 > Khoản 2"])
    result = await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN)
    assert "Điều 1 > Khoản 1" in {c.structure_path for c in result}


async def test_transitive_amendment_chain_is_closed(session_factory):
    base, first_amendment = await seed(session_factory)
    async with session_factory() as session:
        document = LegalDocument(
            document_number="SECOND-AMENDMENT",
            title="Synthetic second amendment",
            document_type="luat",
            minio_key="test/second",
            status="active",
            effective_from=WHEN,
        )
        session.add(document)
        await session.flush()
        session.add_all(
            [
                LegalDocumentRelation(
                    document_id=document.id,
                    related_document_id=first_amendment,
                    relation_type="amends",
                    effective_from=WHEN,
                ),
                LegalChunk(
                    document_id=document.id,
                    structure_path="Điều 1",
                    content="Mức tiếp theo là 41 đơn vị.",
                    level="khoan",
                    status="active",
                    token_count=30,
                ),
            ]
        )
        await session.commit()
    result = await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN)
    assert {c.document_number for c in result} == {"AMEND-SYNTHETIC", "SECOND-AMENDMENT"}


async def test_cyclic_amendment_metadata_does_not_silently_truncate(session_factory):
    base, first_amendment = await seed(session_factory)
    async with session_factory() as session:
        session.add(
            LegalDocumentRelation(
                document_id=base.document_id,
                related_document_id=first_amendment,
                relation_type="amends",
                effective_from=WHEN,
            )
        )
        await session.commit()
    with pytest.raises(IncompleteLegalContext, match="Cyclic"):
        await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN)


@pytest.mark.parametrize("relation_type", ["replaces", "repeals"])
async def test_effective_replacement_or_repeal_needs_validity_reconciliation(session_factory, relation_type):
    base, _ = await seed(session_factory, relation_type=relation_type)
    with pytest.raises(IncompleteLegalContext, match="replacement/repeal"):
        await PgVectorChunkRepository(session_factory).legal_companions([base], WHEN)


async def test_parent_expansion_cannot_reintroduce_expired_or_future_text(session_factory):
    base, _ = await seed(session_factory)
    async with session_factory() as session:
        parent = LegalChunk(
            document_id=base.document_id,
            structure_path="Điều 8",
            content="Future parent",
            token_count=50,
            level="dieu",
            status="active",
            effective_from=date(2032, 1, 1),
        )
        session.add(parent)
        await session.commit()
        parent_id = parent.id
    repository = PgVectorChunkRepository(session_factory)
    assert await repository.parents({parent_id}, WHEN) == {}
    assert parent_id in await repository.parents({parent_id}, date(2032, 1, 1))


async def test_retrieved_transition_is_paired_with_operative_amendments(session_factory):
    _, new_id = await seed(session_factory)
    from sqlalchemy import select

    async with session_factory() as session:
        chunk, document = (
            await session.execute(
                select(LegalChunk, LegalDocument)
                .join(LegalDocument)
                .where(LegalChunk.document_id == new_id, LegalChunk.structure_path == "Điều 2")
            )
        ).one()
        transition = as_passage(chunk, document)
    result = await PgVectorChunkRepository(session_factory).legal_companions([transition], WHEN)
    assert "Điều 1 > Khoản 1" in {c.structure_path for c in result}


async def test_amendment_seed_and_base_seed_do_not_pull_in_disjoint_operative_articles(session_factory):
    base, new_id = await seed(session_factory)
    from sqlalchemy import select

    async with session_factory() as session:
        chunk, document = (
            await session.execute(
                select(LegalChunk, LegalDocument)
                .join(LegalDocument)
                .where(LegalChunk.document_id == new_id, LegalChunk.structure_path == "Điều 1 > Khoản 1")
            )
        ).one()
        amended = as_passage(chunk, document)
    result = await PgVectorChunkRepository(session_factory).legal_companions([base, amended], WHEN)
    assert {c.structure_path for c in result} == {"Điều 1 > Khoản 1", "Điều 2"}
