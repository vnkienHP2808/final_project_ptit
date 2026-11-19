"""Reviewer reads (spec 5.1): list filters, detail, preview with diff, chunk browser with replacements, audit log."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest

from app.infrastructure.persistence.document_registry import SqlAlchemyDocumentRegistry
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import NotFound
from tests.conftest import FakeObjectStorage
from tests.integration.legal_admin_helpers import (
    CHANGED_CLAUSE,
    CLAUSE,
    OWNER,
    REPEAL,
    REVIEWER,
    START,
    SWITCH,
    docx_bytes,
    make_pipeline,
    make_service,
    metadata,
    new_version,
    publish_new,
    stage,
)

pytestmark = pytest.mark.integration


def setup(session_factory):
    storage = FakeObjectStorage()
    return make_service(session_factory, storage), make_pipeline(session_factory, storage)


async def test_list_filters_and_paging(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "10/2026/TT-BTC"), metadata("10/2026/TT-BTC"))
    await publish_new(service, pipeline, docx_bytes(tmp_path, "20/2026/NĐ-CP"),
                      metadata("20/2026/NĐ-CP", document_type="nghi_dinh"))
    draft = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "30_2026"), metadata("30_2026"))
    page = await service.list_documents(size=2)
    assert page["total"] == 3 and len(page["items"]) == 2 and page["page"] == 1
    assert [d["document_number"] for d in (await service.list_documents(q="tt-btc"))["items"]] == ["10/2026/TT-BTC"]
    assert (await service.list_documents(q="%"))["total"] == 0  # typed characters are literal, not wildcards
    assert [d["document_number"] for d in (await service.list_documents(q="0_2"))["items"]] == ["30_2026"]
    assert (await service.list_documents(document_type="nghi_dinh"))["total"] == 1
    assert (await service.list_documents(tax_type="VAT"))["total"] == 2  # the draft has no tax types yet
    pending = (await service.list_documents(status="pending"))["items"]
    assert [d["document_id"] for d in pending] == [draft["document_id"]]
    assert pending[0]["pending_version"]["review_status"] == "ingesting"
    awaiting = (await service.list_documents(status="awaiting_review"))["items"]
    assert [d["document_id"] for d in awaiting] == [draft["document_id"]]
    assert (await service.list_documents(as_of=START - timedelta(days=1)))["total"] == 0
    assert (await service.list_documents(as_of=START + timedelta(days=1)))["total"] == 2


async def test_superseded_and_expired_are_computed_for_the_list_filter(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    r = await publish_new(service, pipeline, docx_bytes(tmp_path, "R/2026"), metadata("R/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    repeals = RelationRequest("repeals", target_document_id=r["document_id"], effective_from=REPEAL)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "X/2026"), metadata("X/2026", REPEAL), [repeals])
    numbers = lambda page: sorted(d["document_number"] for d in page["items"])  # noqa: E731
    assert numbers(await service.list_documents(status="superseded")) == ["A/2026"]
    assert numbers(await service.list_documents(status="expired")) == ["R/2026"]
    assert numbers(await service.list_documents(status="active")) == ["B/2026", "X/2026"]
    assert {d["document_number"]: d["status"] for d in (await service.list_documents())["items"]}["A/2026"] == "active"
    async with session_factory() as session:  # /validity reports the computed status too
        validity = await SqlAlchemyDocumentRegistry(session, None).validity(a["document_id"])
    assert validity["status"] == "superseded"


async def test_future_dated_document_is_not_yet_effective_in_filter_and_detail(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    future = await publish_new(service, pipeline, docx_bytes(tmp_path, "F/2026"),
                               metadata("F/2026", date.today() + timedelta(days=30)))
    numbers = lambda page: sorted(d["document_number"] for d in page["items"])  # noqa: E731
    assert numbers(await service.list_documents(status="not_yet_effective")) == ["F/2026"]
    assert numbers(await service.list_documents(status="active")) == ["A/2026"]
    assert (await service.document(future["document_id"]))["effective_status"] == "not_yet_effective"


async def test_detail_shows_versions_relations_and_chunk_counts(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    draft = await new_version(service, pipeline, b["document_id"],
                              docx_bytes(tmp_path, "B/2026", {CLAUSE: CHANGED_CLAUSE}))
    detail = await service.document(b["document_id"])
    assert detail["active_version_id"] == b["version_id"] and detail["status"] == "active"
    assert [(v["version_no"], v["review_status"]) for v in detail["versions"]] == [(2, "in_review"), (1, "published")]
    assert detail["versions"][1]["published_by"] == 7
    assert detail["pending_version"]["version_id"] == draft["version_id"]
    assert detail["chunk_counts"]["active"] > 0 and detail["chunk_counts"]["staged"] > 0
    [outgoing] = detail["relations"]["outgoing"]
    assert (outgoing["document_id"], outgoing["relation_type"]) == (a["document_id"], "replaces")
    old = await service.document(a["document_id"])
    assert old["status"] == "active" and old["effective_status"] == "superseded"  # computed (plan deviation 4)
    assert [r["document_id"] for r in old["relations"]["incoming"]] == [b["document_id"]]
    with pytest.raises(NotFound):
        await service.document(str(uuid4()))


async def test_preview_lists_the_structure_and_diffs_against_the_active_version(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    preview = await service.preview(v1["document_id"], v2["version_id"], page=1, size=3)
    # a published document with a new version waiting is in the reviewer's queue too
    assert [d["document_id"] for d in (await service.list_documents(status="awaiting_review"))["items"]] == [
        v1["document_id"]]
    assert preview["against_version_id"] == v1["version_id"] and preview["review_status"] == "in_review"
    assert preview["diff"]["changed"] and all(p.startswith("Điều 3") for p in preview["diff"]["changed"])
    assert preview["diff"]["added"] == [] and preview["diff"]["removed"] == []
    assert len(preview["structure"]["items"]) == 3 and preview["structure"]["total"] > 3
    assert {i["status"] for i in preview["structure"]["items"]} == {"staged"}
    assert preview["ingest_report"]["articles"] == 5
    fresh = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    await stage(pipeline, fresh)
    first = await service.preview(fresh["document_id"], fresh["version_id"])
    assert first["against_version_id"] is None and first["diff"]["added"] and first["diff"]["changed"] == []
    with pytest.raises(NotFound):
        await service.preview(v1["document_id"], fresh["version_id"])


async def test_chunks_of_a_replaced_version_stay_readable_with_their_replacement(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    cited = (await service.chunks(v1["document_id"], version_id=v1["version_id"]))["items"][0]["chunk_id"]
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    [chunk] = (await service.chunks(v1["document_id"], chunk_id=cited))["items"]  # spec criterion 4
    assert chunk["status"] == "superseded"
    assert chunk["replaced_by"] == {"version_id": v2["version_id"], "documents": []}
    article = (await service.chunks(v1["document_id"], structure_path="Điều 3", status="active"))["items"]
    assert article and all(i["structure_path"].startswith("Điều 3") and i["status"] == "active" for i in article)
    # reading view: an article chunk already holds its clauses, so the clauses are not listed again
    full = (await service.chunks(v1["document_id"], status="active", size=100))["items"]
    reading = (await service.chunks(v1["document_id"], status="active", reading=True, size=100))["items"]
    articles = {i["structure_path"] for i in full if i["level"] != "khoan"}
    assert articles and {i["structure_path"] for i in reading} >= articles
    assert all(i["level"] != "khoan" or i["structure_path"].split(" > ")[0] not in articles for i in reading)
    assert len(reading) < len(full)

    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    [replaced] = (await service.chunks(a["document_id"], size=1))["items"]
    assert replaced["replaced_by"]["version_id"] is None
    assert [d["document_id"] for d in replaced["replaced_by"]["documents"]] == [b["document_id"]]
    with pytest.raises(NotFound):
        await service.chunks(str(uuid4()))


async def test_audit_log_filters_newest_first(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    b = await service.upload(OWNER, "law.docx", docx_bytes(tmp_path, "B/2026"), metadata("B/2026"))
    everything = await service.audit()
    assert everything["total"] == 3 and everything["items"][0]["document_id"] == b["document_id"]
    assert [e["action"] for e in (await service.audit(document_id=a["document_id"]))["items"]] == ["publish",
                                                                                                    "upload"]
    assert (await service.audit(actor_id=8))["total"] == 1
    assert (await service.audit(action="publish"))["items"][0]["actor_roles"] == ["TAX_REVIEWER"]
    today = datetime.now(UTC).date()
    assert (await service.audit(date_from=today, date_to=today))["total"] == 3
    assert (await service.audit(date_to=today - timedelta(days=1)))["total"] == 0
