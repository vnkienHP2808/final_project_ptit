"""Drafts (spec 5.2, 6.1): upload, new version, POST /ai/documents registration, and their failure paths."""

import asyncio
from datetime import date

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork
from app.models.ai_tables import AIJob, LegalAdminAudit, LegalDocument, LegalDocumentVersion
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import Conflict, InvalidInput, NotFound, ServiceUnavailable
from tests.conftest import FakeObjectStorage
from tests.integration.legal_admin_helpers import REVIEWER, docx_bytes, make_pipeline, make_service, metadata, stage
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration


async def test_upload_creates_a_pending_draft_with_audit_and_a_stage_job(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    created = await service.upload(REVIEWER, "nested/law.docx", docx_bytes(tmp_path, "1/2026/TT"),
                                   metadata("1/2026/TT"), tax_types=["VAT"])
    assert created["status"] == "queued"
    [key] = storage.objects
    assert key.startswith("legal/") and key.endswith("/law.docx")
    async with session_factory() as session:
        document = await session.get(LegalDocument, created["document_id"])
        version = await session.get(LegalDocumentVersion, created["version_id"])
        job = await session.get(AIJob, created["job_id"])
        audit = (await session.scalars(select(LegalAdminAudit))).one()
    assert document.status == "pending" and document.uploaded_by == 7 and document.minio_key == key
    assert version.review_status == "ingesting" and version.version_no == 1 and len(version.file_hash) == 64
    assert version.metadata_snapshot["tax_types"] == ["VAT"] and version.uploaded_by == 7
    assert job.scope == {"document_id": created["document_id"], "version_id": created["version_id"], "mode": "stage"}
    assert job.created_by == 7
    assert (audit.action, audit.actor_id, audit.actor_roles, audit.before) == ("upload", 7, ["TAX_REVIEWER"], None)
    assert audit.after["metadata"]["document_number"] == "1/2026/TT"
    await stage(make_pipeline(session_factory, storage), created)
    async with session_factory() as session:
        assert (await session.get(LegalDocument, created["document_id"])).status == "in_review"


async def test_the_same_file_twice_is_a_409_unless_the_first_failed_or_was_rejected(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    content = docx_bytes(tmp_path, "1/2026/TT")
    first = await service.upload(REVIEWER, "law.docx", content, metadata("1/2026/TT"))
    with pytest.raises(Conflict) as exc:
        await service.upload(REVIEWER, "law.docx", content, metadata("2/2026/TT"))
    assert exc.value.code == "duplicate_file" and exc.value.extra["document_id"] == first["document_id"]
    assert len(storage.objects) == 1  # refused before storing anything
    async with session_factory() as session:
        (await session.get(LegalDocumentVersion, first["version_id"])).review_status = "failed"
        await session.commit()
    again = await service.upload(REVIEWER, "law.docx", content, metadata("2/2026/TT"))
    assert again["document_id"] != first["document_id"]


async def test_a_second_draft_of_one_document_is_refused_even_concurrently(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    results = await asyncio.gather(
        service.upload_version(REVIEWER, document_id, "v2.docx", docx_bytes(tmp_path, "v2"), {}),
        service.upload_version(REVIEWER, document_id, "v3.docx", docx_bytes(tmp_path, "v3"), {}),
        return_exceptions=True,
    )
    conflicts = [r for r in results if isinstance(r, Conflict)]
    assert len(conflicts) == 1 and conflicts[0].code == "pending_version_exists", results
    assert len(storage.objects) == 1
    async with session_factory() as session:
        assert (await session.get(LegalDocument, document_id)).status == "active"


async def test_the_database_allows_one_pending_version_per_document(session_factory):
    document_id = await add_document(session_factory)
    async with session_factory() as session:
        session.add_all([
            LegalDocumentVersion(document_id=document_id, version_no=1, minio_key="a", review_status="in_review"),
            LegalDocumentVersion(document_id=document_id, version_no=2, minio_key="b", review_status="ingesting"),
        ])
        with pytest.raises(IntegrityError):
            await session.commit()


async def test_a_database_error_after_storing_deletes_the_object(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    with pytest.raises(DBAPIError):  # document_number longer than its column: the insert fails after the put
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("X" * 150))
    assert storage.objects == {} and len(storage.deleted) == 1
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(LegalDocument)) == 0


async def test_a_queue_failure_marks_the_draft_failed_instead_of_leaving_it_ingesting(session_factory, tmp_path):
    class BrokenRedis:
        async def xadd(self, *args, **kwargs):
            raise ConnectionError("redis down")

    storage = FakeObjectStorage()
    service = make_service(session_factory, storage, redis=BrokenRedis())
    with pytest.raises(ServiceUnavailable):
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    async with session_factory() as session:
        version = (await session.scalars(select(LegalDocumentVersion))).one()
        document = await session.get(LegalDocument, version.document_id)
    assert version.review_status == "failed" and version.ingest_report["error_code"] == "queue_unavailable"
    assert document.status == "failed" and len(storage.objects) == 1  # the committed draft keeps its file


async def test_upload_version_rules(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    with pytest.raises(NotFound):
        await service.upload_version(REVIEWER, "00000000-0000-0000-0000-000000000000", "v.docx",
                                     docx_bytes(tmp_path, "x"), {})
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(make_pipeline(session_factory, storage), created)
    with pytest.raises(Conflict) as pending:
        await service.upload_version(REVIEWER, created["document_id"], "v2.docx", docx_bytes(tmp_path, "v2"), {})
    assert pending.value.code == "pending_version_exists"
    async with session_factory() as session:  # as after a rejection (Task 9)
        (await session.get(LegalDocumentVersion, created["version_id"])).review_status = "rejected"
        (await session.get(LegalDocument, created["document_id"])).status = "rejected"
        await session.commit()
    again = await service.upload_version(REVIEWER, created["document_id"], "v2.docx", docx_bytes(tmp_path, "v2"),
                                         {"title": "Tiêu đề đã sửa"})
    async with session_factory() as session:
        document = await session.get(LegalDocument, created["document_id"])
        version = await session.get(LegalDocumentVersion, again["version_id"])
    assert document.status == "pending" and version.version_no == 2
    assert version.metadata_snapshot["title"] == "Tiêu đề đã sửa"
    assert version.metadata_snapshot["document_number"] == "1/2026/TT"


async def test_register_stored_turns_replaces_into_a_dated_relation(session_factory, tmp_path):
    old_id = await add_document(session_factory, document_number="OLD/2020", effective_from=date(2020, 1, 1))
    await pipeline(session_factory, tmp_path).run(old_id)
    service = make_service(session_factory, FakeObjectStorage())
    created = await service.register_stored(REVIEWER, None, "legal/java-owned/new.docx",
                                            metadata("NEW/2026", date(2026, 7, 1)), [old_id])
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, created["version_id"])
    assert version.pending_relations == [{"target_document_id": old_id, "relation_type": "replaces",
                                          "effective_from": "2026-07-01", "affected_paths": [], "note": None}]
    assert version.file_hash is None and version.minio_key == "legal/java-owned/new.docx"
    with pytest.raises(InvalidInput) as undated:
        await service.register_stored(REVIEWER, None, "legal/java-owned/other.docx", metadata("OTHER/2026", None),
                                      [old_id])
    assert undated.value.code == "invalid_relation"
    with pytest.raises(InvalidInput):
        await service.register_stored(REVIEWER, None, "legal/data.xlsx", metadata("X/2026"), [])


async def test_two_concurrent_uploads_of_one_file_store_it_once(session_factory, tmp_path, monkeypatch):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    content = docx_bytes(tmp_path, "1/2026/TT")
    # Both uploads pass the pre-check before either commits, so only the unique index can stop the loser.
    original = SqlAlchemyLegalAdminUnitOfWork.find_file
    calls = []
    both_checked = asyncio.Event()

    async def find_file(self, file_hash):
        calls.append(file_hash)
        position = len(calls)
        result = await original(self, file_hash)
        if position <= 2:
            if position == 2:
                both_checked.set()
            await both_checked.wait()
        return result

    monkeypatch.setattr(SqlAlchemyLegalAdminUnitOfWork, "find_file", find_file)
    results = await asyncio.gather(
        service.upload(REVIEWER, "law.docx", content, metadata("1/2026/TT")),
        service.upload(REVIEWER, "law.docx", content, metadata("1/2026/TT-bis")),
        return_exceptions=True,
    )
    winners = [r for r in results if isinstance(r, dict)]
    conflicts = [r for r in results if isinstance(r, Conflict)]
    assert len(winners) == 1 and len(conflicts) == 1 and conflicts[0].code == "duplicate_file", results
    assert conflicts[0].extra == {"document_id": winners[0]["document_id"], "version_id": winners[0]["version_id"]}
    assert len(calls) == 3  # two pre-checks, then the loser's lookup of the winner
    assert len(storage.objects) == 1 and len(storage.deleted) == 1  # the loser's object was removed again
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(LegalDocument)) == 1


async def test_registering_a_new_file_for_an_existing_document_keeps_metadata_java_left_empty(session_factory,
                                                                                              tmp_path):
    document_id = await add_document(session_factory, issuer="Bộ Tài chính")
    await pipeline(session_factory, tmp_path).run(document_id)
    service = make_service(session_factory, FakeObjectStorage())
    created = await service.register_stored(
        REVIEWER, document_id, "legal/java-owned/v2.docx",
        {"document_number": "99/2099/TT-TEST", "title": "v2", "issuer": None, "effective_from": None}, [],
    )
    async with session_factory() as session:
        snapshot = (await session.get(LegalDocumentVersion, created["version_id"])).metadata_snapshot
    assert snapshot["title"] == "v2" and snapshot["issuer"] == "Bộ Tài chính"
    assert snapshot["effective_from"] == "2026-01-01"


async def test_relation_targets_by_number_must_be_unambiguous(session_factory, tmp_path):
    runner = pipeline(session_factory, tmp_path)
    for _ in range(2):
        document_id = await add_document(session_factory, document_number="68/2026/NĐ-CP",
                                         effective_from=date(2020, 1, 1))
        await runner.run(document_id)
    service = make_service(session_factory, FakeObjectStorage())
    relation = RelationRequest("replaces", target_document_number="68/2026/NĐ-CP", effective_from=date(2026, 7, 1))
    with pytest.raises(InvalidInput) as exc:
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "9/2026/TT"),
                             metadata("9/2026/TT", date(2026, 7, 1)), [relation])
    assert exc.value.code == "ambiguous_relation_target" and len(exc.value.extra["candidates"]) == 2


async def test_amended_paths_must_exist_in_the_target(session_factory, tmp_path):
    target_id = await add_document(session_factory, document_number="BASE/2020", effective_from=date(2020, 1, 1))
    await pipeline(session_factory, tmp_path).run(target_id)
    service = make_service(session_factory, FakeObjectStorage())
    bad = RelationRequest("amends", target_document_id=target_id, affected_paths=("Điều 99",))
    with pytest.raises(InvalidInput, match="Điều 99") as exc:
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "AM/2026"),
                             metadata("AM/2026", date(2026, 5, 1)), [bad])
    assert exc.value.code == "invalid_relation"
