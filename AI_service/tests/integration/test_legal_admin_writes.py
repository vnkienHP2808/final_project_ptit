"""Reject, withdraw/reinstate, metadata and relation edits, draft deletion (spec 5.2, 6.3)."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.models.ai_tables import (
    LegalAdminAudit,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
    LegalDocumentVersion,
)
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import Conflict, InvalidInput
from tests.conftest import FakeObjectStorage, RecordingCorpusEvents
from tests.integration.legal_admin_helpers import (
    CHANGED_CLAUSE,
    CLAUSE,
    REVIEWER,
    START,
    SWITCH,
    docx_bytes,
    make_pipeline,
    make_service,
    metadata,
    new_version,
    publish_new,
    search,
    stage,
)

pytestmark = pytest.mark.integration


def setup(session_factory, storage=None):
    storage = storage if storage is not None else FakeObjectStorage()
    events = RecordingCorpusEvents()
    return make_service(session_factory, storage, events), make_pipeline(session_factory, storage), storage, events


async def count(session_factory, model, *where) -> int:
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(model).where(*where))


async def test_reject_deletes_staged_chunks_and_keeps_the_file(session_factory, tmp_path):
    service, pipeline, storage, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    document_id, version_id = created["document_id"], created["version_id"]
    with pytest.raises(InvalidInput) as no_reason:
        await service.reject(REVIEWER, document_id, version_id, "")
    assert no_reason.value.code == "reason_required"
    result = await service.reject(REVIEWER, document_id, version_id, "Sai số hiệu")
    assert result["status"] == "rejected"
    assert await count(session_factory, LegalChunk, LegalChunk.document_id == document_id) == 0
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, version_id)
        audit = await session.scalar(select(LegalAdminAudit).where(LegalAdminAudit.action == "reject"))
    assert version.review_status == "rejected" and audit.reason == "Sai số hiệu"
    assert audit.after["staged_chunks_deleted"] > 0 and len(storage.objects) == 1
    with pytest.raises(Conflict) as again:
        await service.reject(REVIEWER, document_id, version_id, "lần nữa")
    assert again.value.code == "invalid_state"


async def test_rejecting_a_draft_of_an_active_document_keeps_it_active(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.reject(REVIEWER, v1["document_id"], v2["version_id"], "Chưa đúng")
    async with session_factory() as session:
        document = await session.get(LegalDocument, v1["document_id"])
    assert document.status == "active" and document.active_version_id == v1["version_id"]
    assert await search(session_factory)


async def test_a_draft_of_a_document_withdrawn_meanwhile_can_be_rejected(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.withdraw(REVIEWER, v1["document_id"], "Rà soát")
    result = await service.reject(REVIEWER, v1["document_id"], v2["version_id"], "Bỏ bản nháp")
    assert result["status"] == "withdrawn"
    async with session_factory() as session:
        document = await session.get(LegalDocument, v1["document_id"])
        version = await session.get(LegalDocumentVersion, v2["version_id"])
    assert document.status == "withdrawn" and document.active_version_id == v1["version_id"]
    assert version.review_status == "rejected"
    assert await count(session_factory, LegalChunk, LegalChunk.document_version_id == v2["version_id"]) == 0
    assert await search(session_factory) == []  # still out of chat


async def test_withdraw_and_reinstate_only_switch_chat_visibility(session_factory, tmp_path):
    service, pipeline, _, events = setup(session_factory)
    created = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    active = await count(session_factory, LegalChunk, LegalChunk.status == "active")
    await service.withdraw(REVIEWER, created["document_id"], "Đang rà soát")
    assert await search(session_factory) == []
    assert await count(session_factory, LegalChunk, LegalChunk.status == "active") == active
    with pytest.raises(Conflict):
        await service.withdraw(REVIEWER, created["document_id"], "lần nữa")
    await service.reinstate(REVIEWER, created["document_id"], "Đã rà xong")
    assert await search(session_factory)
    assert [p["action"] for p in events.payloads] == ["publish", "withdraw", "reinstate"]


async def test_effective_date_edit_reaches_only_chunks_that_carried_the_old_dates(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    created = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    document_id = created["document_id"]
    own_end, new_from, new_to = START + timedelta(days=60), START + timedelta(days=30), START + timedelta(days=365)
    async with session_factory() as session:
        amended = await session.scalar(select(LegalChunk.id).where(
            LegalChunk.document_id == document_id, LegalChunk.level == "khoan",
            LegalChunk.structure_path.startswith("Điều 3")).limit(1))
        await session.execute(update(LegalChunk).where(LegalChunk.id == amended).values(effective_to=own_end))
        await session.commit()
    await service.update_metadata(REVIEWER, document_id, {"effective_from": new_from, "effective_to": new_to},
                                  "Đính chính ngày")
    async with session_factory() as session:
        rows = (await session.execute(select(LegalChunk.id, LegalChunk.effective_from, LegalChunk.effective_to).where(
            LegalChunk.document_id == document_id, LegalChunk.status == "active"))).all()
        document = await session.get(LegalDocument, document_id)
    windows = {chunk_id: (starts, ends) for chunk_id, starts, ends in rows}
    assert windows.pop(amended) == (new_from, own_end)
    assert set(windows.values()) == {(new_from, new_to)}
    assert (document.effective_from, document.effective_to) == (new_from, new_to)
    with pytest.raises(InvalidInput) as inverted:
        await service.update_metadata(REVIEWER, document_id, {"effective_to": START + timedelta(days=10)}, "sai")
    assert inverted.value.code == "invalid_dates"
    with pytest.raises(InvalidInput) as no_reason:
        await service.update_metadata(REVIEWER, document_id, {"title": "x"}, None)
    assert no_reason.value.code == "reason_required"
    with pytest.raises(InvalidInput):
        await service.update_metadata(REVIEWER, document_id, {"source_type": "user_guide"}, "không sửa được")


async def test_editing_a_never_published_document_also_edits_its_draft(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await service.update_metadata(REVIEWER, created["document_id"], {"title": "Tiêu đề mới"}, "Sửa tiêu đề")
    await stage(pipeline, created)
    await service.publish(REVIEWER, created["document_id"], created["version_id"], None)
    async with session_factory() as session:
        assert (await session.get(LegalDocument, created["document_id"])).title == "Tiêu đề mới"


async def test_editing_a_published_document_with_a_draft_also_edits_the_draft(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.update_metadata(REVIEWER, v1["document_id"], {"title": "Tiêu đề đính chính"}, "Sửa tiêu đề")
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    async with session_factory() as session:  # publishing the draft does not bring the old title back
        assert (await session.get(LegalDocument, v1["document_id"])).title == "Tiêu đề đính chính"


async def test_relations_go_to_the_draft_when_there_is_one_and_apply_otherwise(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH))
    draft = await new_version(service, pipeline, b["document_id"],
                              docx_bytes(tmp_path, "B/2026", {CLAUSE: CHANGED_CLAUSE}))
    relation = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    pending = await service.replace_relations(REVIEWER, b["document_id"], [relation], "Bổ sung quan hệ")
    assert pending["applied"] is False
    async with session_factory() as session:
        assert (await session.get(LegalDocument, a["document_id"])).effective_to is None
        version = await session.get(LegalDocumentVersion, draft["version_id"])
    assert [r["target_document_id"] for r in version.pending_relations] == [a["document_id"]]
    assert await count(session_factory, LegalDocumentRelation) == 0
    await service.reject(REVIEWER, b["document_id"], draft["version_id"], "Bỏ bản nháp")
    applied = await service.replace_relations(REVIEWER, b["document_id"], [relation], "Áp ngay")
    assert applied["applied"] is True
    async with session_factory() as session:
        old = await session.get(LegalDocument, a["document_id"])
    assert old.status == "active" and old.effective_to == SWITCH  # plan deviation 4
    assert await count(session_factory, LegalDocumentRelation) == 1
    await service.withdraw(REVIEWER, a["document_id"], "Rà soát")
    again = await service.replace_relations(REVIEWER, b["document_id"], [relation], "Lưu lại danh sách")
    assert again["applied"] is True  # an existing relation to a target withdrawn since can be saved again
    await service.replace_relations(REVIEWER, b["document_id"], [], "Bỏ quan hệ")
    assert await count(session_factory, LegalDocumentRelation) == 0
    async with session_factory() as session:  # removing a relation does not revert what it applied
        assert (await session.get(LegalDocument, a["document_id"])).effective_to == SWITCH


async def test_a_draft_stuck_in_ingesting_can_be_rejected_and_deleted_after_the_timeout(session_factory, tmp_path):
    service, _, _, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    with pytest.raises(Conflict) as fresh:  # a young draft is still being ingested
        await service.reject(REVIEWER, created["document_id"], created["version_id"], "Kẹt")
    assert fresh.value.code == "version_not_ready"
    async with session_factory() as session:  # the worker died: nothing moved for longer than the timeout
        version = await session.get(LegalDocumentVersion, created["version_id"])
        version.created_at = version.created_at - timedelta(minutes=31)
        await session.commit()
    result = await service.reject(REVIEWER, created["document_id"], created["version_id"], "Kẹt")
    assert result["status"] == "failed"
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, created["version_id"])
    assert version.review_status == "failed" and version.ingest_report["error_code"] == "ingest_timeout"
    await service.delete_draft(REVIEWER, created["document_id"])
    assert await count(session_factory, LegalDocument, LegalDocument.id == created["document_id"]) == 0

    stuck = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, stuck["version_id"])
        version.created_at = version.created_at - timedelta(minutes=31)
        await session.commit()
    await service.delete_draft(REVIEWER, stuck["document_id"])  # DELETE alone also clears a stuck draft
    assert await count(session_factory, LegalDocument, LegalDocument.id == stuck["document_id"]) == 0


async def test_delete_draft_rules(session_factory, tmp_path):
    service, pipeline, storage, _ = setup(session_factory)
    published = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    with pytest.raises(Conflict) as exc:
        await service.delete_draft(REVIEWER, published["document_id"])
    assert exc.value.code == "document_published"
    stored_before = set(storage.objects)
    draft = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    [key] = set(storage.objects) - stored_before
    with pytest.raises(Conflict) as busy:
        await service.delete_draft(REVIEWER, draft["document_id"])
    assert busy.value.code == "invalid_state"  # still ingesting
    await stage(pipeline, draft)
    document_id = draft["document_id"]
    await service.delete_draft(REVIEWER, document_id)
    assert await count(session_factory, LegalDocument, LegalDocument.id == document_id) == 0
    assert await count(session_factory, LegalDocumentVersion, LegalDocumentVersion.document_id == document_id) == 0
    assert await count(session_factory, LegalChunk, LegalChunk.document_id == document_id) == 0
    assert await count(session_factory, LegalAdminAudit, LegalAdminAudit.document_id == document_id,
                       LegalAdminAudit.action == "delete_draft") == 1
    assert key in storage.deleted and key not in storage.objects


async def test_deleting_a_draft_survives_a_missing_or_failing_object_store(session_factory, tmp_path):
    failing = FakeObjectStorage(fail_delete=True)
    service, pipeline, _, _ = setup(session_factory, failing)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    await service.reject(REVIEWER, created["document_id"], created["version_id"], "Sai")
    await service.delete_draft(REVIEWER, created["document_id"])  # the store error is only logged
    assert await count(session_factory, LegalDocument, LegalDocument.id == created["document_id"]) == 0

    storage = FakeObjectStorage()
    service, pipeline, _, _ = setup(session_factory, storage)
    gone = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    await stage(pipeline, gone)
    storage.objects.clear()  # the object vanished from MinIO meanwhile
    await service.reject(REVIEWER, gone["document_id"], gone["version_id"], "Sai")
    await service.delete_draft(REVIEWER, gone["document_id"])
    assert await count(session_factory, LegalDocument, LegalDocument.id == gone["document_id"]) == 0

    storage.objects["legal/java-owned/law.docx"] = docx_bytes(tmp_path, "J/2026")
    java = await service.register_stored(REVIEWER, None, "legal/java-owned/law.docx", metadata("J/2026"), [])
    await stage(pipeline, java)
    await service.reject(REVIEWER, java["document_id"], java["version_id"], "Sai")
    deleted_before = list(storage.deleted)
    await service.delete_draft(REVIEWER, java["document_id"])
    assert storage.deleted == deleted_before and "legal/java-owned/law.docx" in storage.objects


async def test_editing_a_draft_in_review_reaches_its_staged_chunks(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    new_from, new_to = START + timedelta(days=30), START + timedelta(days=365)
    await service.update_metadata(REVIEWER, created["document_id"],
                                  {"effective_from": new_from, "effective_to": new_to, "tax_types": ["VAT"]},
                                  "Đính chính")
    with pytest.raises(InvalidInput) as inverted:  # the draft window is checked too
        await service.update_metadata(REVIEWER, created["document_id"], {"effective_to": START}, "sai")
    assert inverted.value.code == "invalid_dates"
    await service.publish(REVIEWER, created["document_id"], created["version_id"], None)
    async with session_factory() as session:
        rows = (await session.execute(select(LegalChunk.effective_from, LegalChunk.effective_to, LegalChunk.tax_types)
                                      .where(LegalChunk.document_id == created["document_id"],
                                             LegalChunk.status == "active"))).all()
    assert rows and {(a, b, tuple(t)) for a, b, t in rows} == {(new_from, new_to, ("VAT",))}


async def test_resaving_draft_relations_keeps_targets_withdrawn_since(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH))
    await new_version(service, pipeline, b["document_id"], docx_bytes(tmp_path, "B/2026", {CLAUSE: CHANGED_CLAUSE}))
    relation = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    await service.replace_relations(REVIEWER, b["document_id"], [relation], "Lưu")
    await service.withdraw(REVIEWER, a["document_id"], "Rà soát")
    again = await service.replace_relations(REVIEWER, b["document_id"], [relation], "Lưu lại")
    assert again["applied"] is False


async def test_resaving_a_pathless_catalog_amends_is_allowed_but_a_new_one_is_not(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    c = await publish_new(service, pipeline, docx_bytes(tmp_path, "C/2026"), metadata("C/2026"))
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH))
    async with session_factory() as session:  # as scripts/ingest_corpus.py stores a catalog amends: no paths
        session.add(LegalDocumentRelation(document_id=b["document_id"], related_document_id=a["document_id"],
                                          relation_type="amends", effective_from=SWITCH, affected_paths=[]))
        await session.commit()
    current = RelationRequest("amends", target_document_id=a["document_id"], effective_from=SWITCH)
    result = await service.replace_relations(REVIEWER, b["document_id"], [current], "Lưu lại danh sách")
    assert result["applied"] is True and result["relations"][0]["affected_paths"] == []
    async with session_factory() as session:
        assert all(ends is None for ends in await session.scalars(select(LegalChunk.effective_to).where(
            LegalChunk.document_id == a["document_id"], LegalChunk.status == "active")))
    new = RelationRequest("amends", target_document_id=c["document_id"], effective_from=SWITCH)
    with pytest.raises(InvalidInput, match="affected path") as exc:
        await service.replace_relations(REVIEWER, b["document_id"], [current, new], "Thêm sửa đổi")
    assert exc.value.code == "invalid_relation"


async def test_repointing_a_replaces_relation_is_not_a_false_cycle(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH))
    c = await publish_new(service, pipeline, docx_bytes(tmp_path, "C/2026"), metadata("C/2026", SWITCH))
    await service.replace_relations(
        REVIEWER, b["document_id"], [RelationRequest("replaces", target_document_id=a["document_id"],
                                                     effective_from=SWITCH)], "B thay A")
    # Same PUT drops B->A and adds B->C; then C->B would only be a cycle if the dropped edge still counted.
    await service.replace_relations(
        REVIEWER, b["document_id"], [RelationRequest("replaces", target_document_id=c["document_id"],
                                                     effective_from=SWITCH + timedelta(days=1))], "Đổi đích")
    result = await service.replace_relations(
        REVIEWER, a["document_id"], [RelationRequest("replaces", target_document_id=b["document_id"],
                                                     effective_from=SWITCH + timedelta(days=2))], "A thay B")
    assert result["applied"] is True
