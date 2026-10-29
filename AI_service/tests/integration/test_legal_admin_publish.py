"""Publish and rollback (spec 6.2, 6.3): atomic swap, expected active version, relations, events, audit."""

import asyncio
import warnings
from uuid import uuid4

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.exc import SADeprecationWarning

from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork
from app.models.ai_tables import (
    LegalAdminAudit,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
    LegalDocumentVersion,
    TaxRule,
)
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import Conflict, InvalidInput, NotFound
from tests.conftest import FakeEmbeddingService, FakeObjectStorage, RecordingCorpusEvents
from tests.integration.legal_admin_helpers import (
    AMEND,
    BEFORE_SWITCH,
    CHANGED_CLAUSE,
    CLAUSE,
    REPEAL,
    REVIEWER,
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


def setup(session_factory, embedder=None):
    storage, events = FakeObjectStorage(), RecordingCorpusEvents()
    return make_service(session_factory, storage, events), make_pipeline(session_factory, storage, embedder), events


async def version_statuses(session_factory, version_id: str) -> set[str]:
    async with session_factory() as session:
        return set(await session.scalars(
            select(LegalChunk.status).where(LegalChunk.document_version_id == version_id)
        ))


async def active_windows(session_factory, document_id: str) -> list[tuple[str, object]]:
    async with session_factory() as session:
        return (await session.execute(select(LegalChunk.structure_path, LegalChunk.effective_to).where(
            LegalChunk.document_id == document_id, LegalChunk.status == "active"))).all()


class HeldCommit:
    """Wraps a unit of work so its commit waits for `release`: the transaction stays open with its locks held."""

    def __init__(self, inner, reached: asyncio.Event, release: asyncio.Event) -> None:
        self.inner, self.reached, self.release = inner, reached, release

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def __aenter__(self):
        await self.inner.__aenter__()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.inner.__aexit__(*exc)

    async def commit(self) -> None:
        self.reached.set()
        await self.release.wait()
        await self.inner.commit()


async def wait_for_lock_waiter(session_factory, timeout: float = 10.0) -> None:
    """Until some backend waits for an advisory lock (the second request is blocked behind the first)."""
    async with asyncio.timeout(timeout):
        while True:
            async with session_factory() as session:
                waiting = await session.scalar(
                    text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted")
                )
            if waiting:
                return
            await asyncio.sleep(0.05)


async def test_a_new_document_is_invisible_until_published(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    assert await search(session_factory) == []
    result = await service.publish(REVIEWER, created["document_id"], created["version_id"], None)
    assert result["status"] == "active" and result["active_version_id"] == created["version_id"]
    found = await search(session_factory)
    assert found and {c.document_id for c in found} == {created["document_id"]}
    async with session_factory() as session:
        document = await session.get(LegalDocument, created["document_id"])
        version = await session.get(LegalDocumentVersion, created["version_id"])
        audit = await session.scalar(select(LegalAdminAudit).where(LegalAdminAudit.action == "publish"))
    assert document.status == "active" and document.chunk_count > 0 and document.tax_types == ["VAT"]
    assert version.review_status == "published" and version.published_by == 7 and version.published_at
    assert audit.before["status"] == "in_review" and audit.after["status"] == "active"
    assert events.payloads == [{"document_id": created["document_id"], "version_id": created["version_id"],
                                "action": "publish", "related_document_ids": [], "tax_types": ["VAT"]}]


async def test_a_new_version_reaches_chat_only_when_published(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    old = {c.chunk_id for c in await search(session_factory)}
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    assert {c.chunk_id for c in await search(session_factory)} <= old  # spec criterion 2
    with pytest.raises(Conflict) as stale:
        await service.publish(REVIEWER, v1["document_id"], v2["version_id"], None)
    assert stale.value.code == "stale_active_version"
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    assert await version_statuses(session_factory, v1["version_id"]) == {"superseded"}
    assert await version_statuses(session_factory, v2["version_id"]) == {"active"}
    now = {c.chunk_id for c in await search(session_factory)}
    assert now and not now & old


async def test_publishing_a_version_that_is_still_ingesting_is_refused(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    with pytest.raises(Conflict) as exc:
        await service.publish(REVIEWER, created["document_id"], created["version_id"], None)
    assert exc.value.code == "version_not_ready"
    async with session_factory() as session:
        assert (await session.get(LegalDocument, created["document_id"])).status == "pending"
        assert (await session.get(LegalDocumentVersion, created["version_id"])).review_status == "ingesting"
        assert await session.scalar(select(LegalAdminAudit).where(LegalAdminAudit.action == "publish")) is None
    assert events.payloads == []
    with pytest.raises(NotFound):
        await service.publish(REVIEWER, created["document_id"], str(uuid4()), None)
    await stage(pipeline, created)  # the worker still finishes normally afterwards
    await service.publish(REVIEWER, created["document_id"], created["version_id"], None)


async def test_publishing_a_version_without_staged_chunks_is_refused_and_changes_nothing(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    old = {c.chunk_id for c in await search(session_factory)}
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    async with session_factory() as session:
        await session.execute(delete(LegalChunk).where(LegalChunk.document_version_id == v2["version_id"],
                                                       LegalChunk.parent_chunk_id.is_not(None)))
        await session.execute(delete(LegalChunk).where(LegalChunk.document_version_id == v2["version_id"]))
        await session.commit()
    with pytest.raises(Conflict) as exc:
        await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    assert exc.value.code == "invalid_state"
    assert {c.chunk_id for c in await search(session_factory)} == old
    async with session_factory() as session:
        document = await session.get(LegalDocument, v1["document_id"])
        version = await session.get(LegalDocumentVersion, v2["version_id"])
        audits = list(await session.scalars(select(LegalAdminAudit.action)))
    assert document.active_version_id == v1["version_id"] and version.review_status == "in_review"
    assert audits.count("publish") == 1 and len(events.payloads) == 1  # only v1's publish


async def test_two_concurrent_publishes_let_exactly_one_through(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    reached, release = asyncio.Event(), asyncio.Event()
    plain = service.uow_factory
    factories = iter([lambda: HeldCommit(plain(), reached, release)])
    service.uow_factory = lambda: next(factories, plain)()

    def publish():
        return service.publish(REVIEWER, created["document_id"], created["version_id"], None)

    # The first request has done every check and written the swap, but has not committed; the second starts then.
    first = asyncio.create_task(publish())
    await asyncio.wait_for(reached.wait(), 10)
    second = asyncio.create_task(publish())
    await wait_for_lock_waiter(session_factory)
    assert not first.done() and not second.done()
    release.set()
    results = await asyncio.gather(first, second, return_exceptions=True)
    assert isinstance(results[0], dict), results
    assert isinstance(results[1], Conflict) and results[1].code == "invalid_state", results
    assert len(events.payloads) == 1
    async with session_factory() as session:
        audits = list(await session.scalars(select(LegalAdminAudit).where(LegalAdminAudit.action == "publish")))
    assert len(audits) == 1


async def test_b_replacing_a_ends_a_and_keeps_answering_the_past(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    async with session_factory() as session:
        old = await session.get(LegalDocument, a["document_id"])
        relation = await session.scalar(select(LegalDocumentRelation))
    # Plan deviation 4: the target keeps status active and its active chunks, with an exclusive end date.
    assert old.status == "active" and old.effective_to == SWITCH
    assert {ends for _, ends in await active_windows(session_factory, a["document_id"])} == {SWITCH}
    assert (relation.document_id, relation.related_document_id, relation.relation_type, relation.effective_from) == (
        b["document_id"], a["document_id"], "replaces", SWITCH)
    past = await search(session_factory, BEFORE_SWITCH)
    assert past and {c.document_id for c in past} == {a["document_id"]}  # spec criterion 3
    now = await search(session_factory)
    assert now and {c.document_id for c in now} == {b["document_id"]}
    assert events.payloads[-1]["related_document_ids"] == [a["document_id"]]


async def test_amends_ends_only_the_affected_chunks_and_repeals_ends_the_target(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    base = await publish_new(service, pipeline, docx_bytes(tmp_path, "BASE/2026"), metadata("BASE/2026"))
    amends = RelationRequest("amends", target_document_id=base["document_id"], affected_paths=("Điều 3",))
    await publish_new(service, pipeline, docx_bytes(tmp_path, "AM/2026"), metadata("AM/2026", AMEND), [amends])
    rows = await active_windows(session_factory, base["document_id"])
    ended = {path for path, ends in rows if ends == AMEND}
    assert ended and all(path.startswith("Điều 3") for path in ended)
    assert all(ends is None for path, ends in rows if not path.startswith("Điều 3"))
    repeals = RelationRequest("repeals", target_document_id=base["document_id"], effective_from=REPEAL)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "REP/2026"), metadata("REP/2026", REPEAL), [repeals])
    async with session_factory() as session:
        repealed = await session.get(LegalDocument, base["document_id"])
    assert repealed.status == "active" and repealed.effective_to == REPEAL  # shown as expired (Task 11)


async def test_a_new_version_keeps_the_ends_other_documents_declared(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    base = await publish_new(service, pipeline, docx_bytes(tmp_path, "BASE/2026"), metadata("BASE/2026"))
    amends = RelationRequest("amends", target_document_id=base["document_id"], affected_paths=("Điều 3",))
    await publish_new(service, pipeline, docx_bytes(tmp_path, "AM/2026"), metadata("AM/2026", AMEND), [amends])
    replaces = RelationRequest("replaces", target_document_id=base["document_id"], effective_from=SWITCH)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "NEW/2026"), metadata("NEW/2026", SWITCH), [replaces])
    v2 = await new_version(service, pipeline, base["document_id"],
                           docx_bytes(tmp_path, "BASE/2026", {CLAUSE: CHANGED_CLAUSE}), {"effective_to": None})
    await service.publish(REVIEWER, base["document_id"], v2["version_id"], base["version_id"])
    rows = await active_windows(session_factory, base["document_id"])
    assert rows and all(ends == (AMEND if path.startswith("Điều 3") else SWITCH) for path, ends in rows), rows
    async with session_factory() as session:
        assert (await session.get(LegalDocument, base["document_id"])).effective_to == SWITCH


@pytest.mark.parametrize("stored_paths", [[], None])
async def test_a_pathless_amends_never_ends_the_whole_target(session_factory, tmp_path, stored_paths):
    """10 of 11 catalog `amends` carry no paths (the CLI stores []): publishing or restoring the target must not end
    every chunk of it (an empty or_() would match all rows)."""
    service, pipeline, _ = setup(session_factory)
    base = await publish_new(service, pipeline, docx_bytes(tmp_path, "BASE/2026"), metadata("BASE/2026"))
    source = await publish_new(service, pipeline, docx_bytes(tmp_path, "AM/2026"), metadata("AM/2026", AMEND))
    async with session_factory() as session:
        session.add(LegalDocumentRelation(document_id=source["document_id"], related_document_id=base["document_id"],
                                          relation_type="amends", effective_from=AMEND, affected_paths=stored_paths))
        await session.commit()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        v2 = await new_version(service, pipeline, base["document_id"],
                               docx_bytes(tmp_path, "BASE/2026", {CLAUSE: CHANGED_CLAUSE}))
        await service.publish(REVIEWER, base["document_id"], v2["version_id"], base["version_id"])
        rows = await active_windows(session_factory, base["document_id"])
        assert rows and all(ends is None for _, ends in rows), rows
        assert base["document_id"] in {c.document_id for c in await search(session_factory)}
        await service.restore(REVIEWER, base["document_id"], base["version_id"], v2["version_id"], "Bản 2 sai")
        rows = await active_windows(session_factory, base["document_id"])
        assert rows and all(ends is None for _, ends in rows), rows
        assert base["document_id"] in {c.document_id for c in await search(session_factory)}
    assert not [w for w in caught if issubclass(w.category, SADeprecationWarning)], [str(w.message) for w in caught]


async def test_restore_reactivates_the_old_chunks_without_embedding(session_factory, tmp_path):
    embedder = FakeEmbeddingService()
    service, pipeline, events = setup(session_factory, embedder)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    calls = len(embedder.calls)
    with pytest.raises(InvalidInput):
        await service.restore(REVIEWER, v1["document_id"], v1["version_id"], v2["version_id"], " ")
    result = await service.restore(REVIEWER, v1["document_id"], v1["version_id"], v2["version_id"],
                                   "Bản mới sai số liệu")
    assert result["active_version_id"] == v1["version_id"] and len(embedder.calls) == calls  # spec 6.3
    assert await version_statuses(session_factory, v1["version_id"]) == {"active"}
    assert await version_statuses(session_factory, v2["version_id"]) == {"superseded"}
    async with session_factory() as session:
        document = await session.get(LegalDocument, v1["document_id"])
        first = await session.get(LegalDocumentVersion, v1["version_id"])
        audit = await session.scalar(select(LegalAdminAudit).where(LegalAdminAudit.action == "restore_version"))
    assert document.minio_key == first.minio_key and audit.reason == "Bản mới sai số liệu"
    assert events.payloads[-1]["action"] == "restore_version"


async def rule_states(session_factory, rule_ids: list[str]) -> list[bool]:
    async with session_factory() as session:
        return [(await session.get(TaxRule, rule_id)).is_active for rule_id in rule_ids]


async def test_restore_brings_back_the_tax_rules_of_the_restored_version(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    rules = [TaxRule(rule_type="confirmed", legal_document_id=v1["document_id"], legal_version_id=v["version_id"],
                     allowed_rates=[0.0]) for v in (v1, v2)]
    async with session_factory() as session:
        session.add_all(rules)
        await session.commit()
    rule_ids = [rule.id for rule in rules]
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    assert await rule_states(session_factory, rule_ids) == [False, True]
    await service.restore(REVIEWER, v1["document_id"], v1["version_id"], v2["version_id"], "Bản mới sai")
    assert await rule_states(session_factory, rule_ids) == [True, False]


async def published_pair(service, pipeline, tmp_path):
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    return v1, v2


async def assert_v2_still_live(session_factory, events, v1, v2, event_count: int) -> None:
    assert await version_statuses(session_factory, v2["version_id"]) == {"active"}
    assert await version_statuses(session_factory, v1["version_id"]) <= {"superseded"}
    async with session_factory() as session:
        assert (await session.get(LegalDocument, v1["document_id"])).active_version_id == v2["version_id"]
        assert await session.scalar(
            select(LegalAdminAudit).where(LegalAdminAudit.action == "restore_version")) is None
    assert len(events.payloads) == event_count


async def test_restore_of_a_migrated_legacy_version_is_refused(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    v1, v2 = await published_pair(service, pipeline, tmp_path)
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, v1["version_id"])
        version.metadata_snapshot = {**version.metadata_snapshot, "legacy": True}  # as migration 0004 wrote it
        await session.commit()
    with pytest.raises(Conflict) as exc:
        await service.restore(REVIEWER, v1["document_id"], v1["version_id"], v2["version_id"], "Bản mới sai")
    assert exc.value.code == "invalid_state" and "legacy" in str(exc.value)
    await assert_v2_still_live(session_factory, events, v1, v2, 2)


async def test_restore_of_a_version_without_chunks_is_refused_and_changes_nothing(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    v1, v2 = await published_pair(service, pipeline, tmp_path)
    async with session_factory() as session:
        await session.execute(delete(LegalChunk).where(LegalChunk.document_version_id == v1["version_id"]))
        await session.commit()
    with pytest.raises(Conflict) as exc:
        await service.restore(REVIEWER, v1["document_id"], v1["version_id"], v2["version_id"], "Bản mới sai")
    assert exc.value.code == "invalid_state"
    await assert_v2_still_live(session_factory, events, v1, v2, 2)


async def test_a_failure_inside_publish_leaves_the_old_version_live(session_factory, tmp_path, monkeypatch):
    service, pipeline, events = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    old = {c.chunk_id for c in await search(session_factory)}
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))

    async def broken_audit(*args, **kwargs):  # after the chunk swap and relations, before the commit
        raise RuntimeError("audit store down")

    monkeypatch.setattr(SqlAlchemyLegalAdminUnitOfWork, "add_audit", broken_audit)
    with pytest.raises(RuntimeError):
        await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    assert await version_statuses(session_factory, v1["version_id"]) == {"active"}
    assert await version_statuses(session_factory, v2["version_id"]) == {"staged"}
    assert {c.chunk_id for c in await search(session_factory)} == old
    async with session_factory() as session:
        assert (await session.get(LegalDocument, v1["document_id"])).active_version_id == v1["version_id"]
        assert (await session.get(LegalDocumentVersion, v2["version_id"])).review_status == "in_review"
    assert len(events.payloads) == 1  # only v1's publish


async def test_rollback_after_a_replaces_relation_keeps_the_target_ended(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    b2 = await new_version(service, pipeline, b1["document_id"],
                           docx_bytes(tmp_path, "B/2026", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, b1["document_id"], b2["version_id"], b1["version_id"])
    with pytest.raises(Conflict) as same:
        await service.restore(REVIEWER, b1["document_id"], b2["version_id"], b2["version_id"], "thử")
    assert same.value.code == "invalid_state"
    result = await service.restore(REVIEWER, b1["document_id"], b1["version_id"], b2["version_id"], "Bản 2 sai")
    assert result["related_document_ids"] == []
    async with session_factory() as session:
        old = await session.get(LegalDocument, a["document_id"])
        relations = list(await session.scalars(select(LegalDocumentRelation)))
    assert old.status == "active" and old.effective_to == SWITCH
    assert [(r.document_id, r.related_document_id) for r in relations] == [(b1["document_id"], a["document_id"])]


async def test_publish_rechecks_relations_whose_target_changed(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH),
                             [replaces])
    await stage(pipeline, b)
    async with session_factory() as session:
        (await session.get(LegalDocument, a["document_id"])).status = "withdrawn"
        await session.commit()
    with pytest.raises(InvalidInput) as exc:
        await service.publish(REVIEWER, b["document_id"], b["version_id"], None)
    assert exc.value.code == "invalid_relation"
    async with session_factory() as session:
        assert (await session.get(LegalDocument, b["document_id"])).status == "in_review"
