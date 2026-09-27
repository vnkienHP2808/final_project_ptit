"""Reproductions of the final-review findings that need PostgreSQL."""

import asyncio
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app.config import Settings
from app.graphs.tax_qa.nodes import TaxQADeps
from app.models.ai_tables import LegalChunk, LegalDocument
from app.services.chat import ChatService
from app.services.ingestion.extract import IngestionError
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService
from tests.integration.test_api_flow import client, gateway  # noqa: F401  (fixtures)
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration


async def test_reregistering_an_active_document_keeps_it_searchable(client, session_factory, tmp_path) -> None:  # noqa: F811
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    response = await client.post(
        "/ai/documents",
        json={
            "document_id": document_id,
            "minio_key": "legal/v2.docx",
            "document_number": "99/2099/TT-TEST",
            "title": "v2",
        },
    )
    assert response.status_code == 200
    async with session_factory() as session:
        assert (await session.get(LegalDocument, document_id)).status == "active"


async def test_failed_reingestion_keeps_previous_chunks_active(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        document.minio_key = "legal/broken.xlsx"
        await session.commit()
    with pytest.raises(IngestionError):
        await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        assert document.status == "active" and document.error == "unsupported_format"


async def test_superseding_with_a_future_document_keeps_current_law_in_force(session_factory, tmp_path) -> None:
    future = date.today() + timedelta(days=90)
    old_id = await add_document(session_factory, document_number="OLD")
    new_id = await add_document(session_factory, document_number="NEW", effective_from=future)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(old_id)
    await runner.run(new_id, replaces=[old_id])
    async with session_factory() as session:
        old = await session.get(LegalDocument, old_id)
        assert old.status == "active" and old.effective_to == future
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    today = await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"])
    assert today and {c.document_number for c in today} == {"OLD"}
    later = await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"], on_date=future + timedelta(days=1))
    assert later and {c.document_number for c in later} == {"NEW"}


async def test_concurrent_ingestion_of_one_document_leaves_a_single_chunk_set(session_factory, tmp_path) -> None:
    document_id = await add_document(session_factory)
    first = pipeline(session_factory, tmp_path / "a") if (tmp_path / "a").mkdir() is None else None
    second = pipeline(session_factory, tmp_path / "b") if (tmp_path / "b").mkdir() is None else None
    summaries = await asyncio.gather(first.run(document_id), second.run(document_id))
    async with session_factory() as session:
        total = await session.scalar(select(func.count()).select_from(LegalChunk))
    assert total == summaries[0]["chunks"] + summaries[0]["articles"]


async def test_non_uuid_ids_are_rejected_with_422(client) -> None:  # noqa: F811
    assert (await client.get("/ai/documents/42/status")).status_code == 422
    assert (await client.get("/ai/jobs/42")).status_code == 422
    body = {"document_id": "42", "minio_key": "legal/a.docx", "document_number": "X", "title": "Y"}
    assert (await client.post("/ai/documents", json=body)).status_code == 422


async def test_chat_sessions_belong_to_their_user(session_factory) -> None:
    from app.graphs.tax_qa.schemas import IntentResult
    from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, retrieved

    out_of_scope = base_gateway(intent=IntentResult(intent="out_of_scope", tax_type=None, confidence=1))
    deps = TaxQADeps(out_of_scope, FakeRetrieval([retrieved("a", 0.8)]), Settings(_env_file=None))
    service = ChatService(session_factory, deps)
    await service.ask("owned", "Thuế suất xuất khẩu?", {}, 42)
    with pytest.raises(HTTPException) as exc:
        await service.ask("owned", "Câu hỏi của người khác", {}, 43)
    assert exc.value.status_code == 403
    with pytest.raises(HTTPException) as exc:
        await service.history("owned", 43)
    assert exc.value.status_code == 403
    assert (await service.history("owned", 42))["messages"]


async def test_new_chat_session_is_titled_from_its_first_question(session_factory) -> None:
    from app.graphs.tax_qa.schemas import IntentResult
    from app.models.ai_tables import ChatSession
    from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, retrieved

    out_of_scope = base_gateway(intent=IntentResult(intent="out_of_scope", tax_type=None, confidence=1))
    deps = TaxQADeps(out_of_scope, FakeRetrieval([retrieved("a", 0.8)]), Settings(_env_file=None))
    service = ChatService(session_factory, deps)
    first = "  Hàng xuất khẩu chịu thuế suất GTGT bao nhiêu? " + "x" * 300
    await service.ask("titled", first, {}, 42)
    await service.ask("titled", "Còn dịch vụ tín dụng thì sao?", {}, 42)
    async with session_factory() as session:
        chat = await session.get(ChatSession, "titled")
    assert chat.user_id == 42
    assert chat.title.startswith("Hàng xuất khẩu chịu thuế suất GTGT bao nhiêu?")
    assert len(chat.title) <= 255
    history = await service.history("titled", 42)
    assert history["title"] == chat.title


async def test_migration_0003_keeps_numeric_user_ids_and_drops_the_rest() -> None:
    """Existing string user ids ('42', 'dev') are converted to BIGINT without losing numeric ones."""
    import os

    import asyncpg
    from alembic import command
    from alembic.config import Config

    from tests.integration.conftest import TEST_DATABASE_URL

    raw = TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://").rsplit("/", 1)[0]
    admin = await asyncpg.connect(raw + "/postgres")
    await admin.execute("DROP DATABASE IF EXISTS ai_migration_data_test")
    await admin.execute("CREATE DATABASE ai_migration_data_test")
    await admin.close()

    config = Config(str(Path(__file__).parents[2] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).parents[2] / "migrations"))
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL.rsplit("/", 1)[0] + "/ai_migration_data_test"
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        await asyncio.to_thread(command.upgrade, config, "0002")
        conn = await asyncpg.connect(raw + "/ai_migration_data_test")
        await conn.execute(
            "INSERT INTO chat_sessions (id, user_id, status, company_context, created_at, updated_at) VALUES "
            "('s-num', '42', 'active', '{}', now(), now()), ('s-dev', 'dev', 'active', '{}', now(), now())"
        )
        await conn.close()

        await asyncio.to_thread(command.upgrade, config, "head")
        conn = await asyncpg.connect(raw + "/ai_migration_data_test")
        rows = dict(await conn.fetch("SELECT id, user_id FROM chat_sessions"))
        await conn.close()
        assert rows == {"s-num": 42, "s-dev": None}

        await asyncio.to_thread(command.downgrade, config, "0002")
        conn = await asyncpg.connect(raw + "/ai_migration_data_test")
        assert await conn.fetchval("SELECT user_id FROM chat_sessions WHERE id = 's-num'") == "42"
        await conn.close()
    finally:
        os.environ.pop("DATABASE_URL", None)
        get_settings.cache_clear()


async def test_selective_source_filter_still_finds_rows_through_hnsw(session_factory) -> None:
    embedder = FakeEmbeddingService()
    async with session_factory() as session:
        legal = LegalDocument(document_number="L", title="L", document_type="luat", minio_key="l.docx", status="active")
        guide = LegalDocument(
            document_number="G",
            title="G",
            document_type="user_guide",
            minio_key="g.docx",
            status="active",
            source_type="user_guide",
        )
        session.add_all([legal, guide])
        await session.flush()
        texts = [f"Nội dung pháp luật số {i} về thuế" for i in range(300)]
        vectors = await embedder.embed_batch(texts)
        session.add_all(
            LegalChunk(
                document_id=legal.id,
                structure_path=f"Điều {i}",
                content=t,
                token_count=10,
                embedding=v,
                embedding_model=embedder.model_name,
            )
            for i, (t, v) in enumerate(zip(texts, vectors, strict=True))
        )
        guides = ["Hướng dẫn xuất bảng kê A", "Hướng dẫn xuất bảng kê B", "Hướng dẫn xuất bảng kê C"]
        for i, (t, v) in enumerate(zip(guides, await embedder.embed_batch(guides), strict=True)):
            session.add(
                LegalChunk(
                    document_id=guide.id,
                    structure_path=f"Mục {i}",
                    content=t,
                    token_count=5,
                    embedding=v,
                    embedding_model=embedder.model_name,
                )
            )
        await session.commit()
    service = RetrievalService(session_factory, embedder, settings=Settings(_env_file=None))
    results = await service.hybrid_search(texts[5], [], source_type="user_guide")
    assert len(results) == 3


def test_initial_migration_is_explicit_not_create_all() -> None:
    source = (Path(__file__).parents[2] / "migrations/versions/0001_init.py").read_text(encoding="utf-8")
    assert "create_all" not in source and "op.create_table" in source


async def test_migration_upgrade_matches_models_on_a_fresh_database() -> None:
    import os

    import asyncpg
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.models import Base
    from tests.integration.conftest import TEST_DATABASE_URL

    url = TEST_DATABASE_URL.rsplit("/", 1)[0] + "/ai_migration_test"
    admin = await asyncpg.connect(
        TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://").rsplit("/", 1)[0] + "/postgres"
    )
    await admin.execute("DROP DATABASE IF EXISTS ai_migration_test")
    await admin.execute("CREATE DATABASE ai_migration_test")
    await admin.close()

    config = Config(str(Path(__file__).parents[2] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).parents[2] / "migrations"))
    os.environ["DATABASE_URL"] = url
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        await asyncio.to_thread(command.upgrade, config, "head")
        engine = create_async_engine(url)
        async with engine.connect() as conn:
            diff = await conn.run_sync(lambda sync: compare_metadata(MigrationContext.configure(sync), Base.metadata))
        await engine.dispose()
        assert diff == []
        await asyncio.to_thread(command.downgrade, config, "base")
    finally:
        os.environ.pop("DATABASE_URL", None)
        get_settings.cache_clear()
