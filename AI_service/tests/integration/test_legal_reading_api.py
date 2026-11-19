"""Reading page reads (spec 2026-11-19-legal-reader §3): the whole text of a version with its outline, the cited
chunk's place, the original file."""

import pytest
from sqlalchemy import select

from app.infrastructure.persistence.models import LegalChunk, LegalDocumentVersion
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import NotFound
from tests.conftest import FakeObjectStorage
from tests.integration.legal_admin_helpers import (
    AMEND,
    CHANGED_CLAUSE,
    CLAUSE,
    REVIEWER,
    docx_bytes,
    make_pipeline,
    make_service,
    metadata,
    new_version,
    publish_new,
)

pytestmark = pytest.mark.integration


def setup(session_factory):
    storage = FakeObjectStorage()
    return make_service(session_factory, storage), make_pipeline(session_factory, storage), storage


async def test_the_whole_text_with_its_chapters_preamble_and_original_file(session_factory, tmp_path):
    service, pipeline, storage = setup(session_factory)
    content = docx_bytes(tmp_path, "10/2026/TT-BTC")
    created = await publish_new(service, pipeline, content, metadata("10/2026/TT-BTC"))
    view = await service.reading(created["document_id"])

    assert view["outline_available"] and view["version"]["is_active"] and view["version"]["file_ext"] == "docx"
    assert view["preamble"] == ["Căn cứ Luật Thuế giá trị gia tăng mẫu;",
                                "Bộ trưởng Bộ Tài chính ban hành Thông tư mẫu."]
    kinds = [(b["kind"], b.get("label") or b.get("path")) for b in view["blocks"]]
    assert kinds[:3] == [("chapter", "Chương I"), ("article", "Điều 1"), ("article", "Điều 2")]
    assert ("section", "Mục 1") in kinds and kinds.index(("section", "Mục 1")) + 1 == kinds.index(("article", "Điều 3"))
    article3 = next(b for b in view["blocks"] if b.get("path") == "Điều 3")
    assert article3["content"].startswith("Điều 3. Thuế suất 0%\n" + CLAUSE)
    assert view["focus"] is None and view["relations"] == {"outgoing": [], "incoming": []}

    stored, ext = await service.original_file(created["document_id"], created["version_id"])
    assert stored == content and ext == "docx"


async def test_a_cited_clause_is_placed_in_its_article(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    created = await publish_new(service, pipeline, docx_bytes(tmp_path, "11/2026/TT-BTC"), metadata("11/2026/TT-BTC"))
    async with session_factory() as session:
        clause = await session.scalar(select(LegalChunk).where(LegalChunk.document_id == created["document_id"],
                                                               LegalChunk.level == "khoan",
                                                               LegalChunk.structure_path.startswith("Điều 3")))
    view = await service.reading(created["document_id"], chunk_id=clause.id)
    focus = view["focus"]
    block = next(b for b in view["blocks"] if b.get("chunk_id") == focus["block_chunk_id"])
    assert block["path"] == "Điều 3" and focus["status"] == "active"
    assert CLAUSE in block["content"][focus["start"]:focus["end"]]


async def test_a_chunk_cited_from_an_older_version_says_so(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    first = await publish_new(service, pipeline, docx_bytes(tmp_path, "12/2026/TT-BTC"), metadata("12/2026/TT-BTC"))
    async with session_factory() as session:
        old = await session.scalar(select(LegalChunk).where(LegalChunk.document_version_id == first["version_id"],
                                                            LegalChunk.level == "khoan",
                                                            LegalChunk.structure_path.startswith("Điều 3")))
    second = await new_version(service, pipeline, first["document_id"],
                               docx_bytes(tmp_path, "12/2026/TT-BTC", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, first["document_id"], second["version_id"], first["version_id"])

    view = await service.reading(first["document_id"], chunk_id=old.id)
    assert view["version"]["version_id"] == second["version_id"]
    assert view["focus"]["version_id"] == first["version_id"] and view["focus"]["block_chunk_id"] is None
    assert view["focus"]["replaced_by"]["version_id"] == second["version_id"]
    # the older version is still readable, with the citation in place
    older = await service.reading(first["document_id"], version_id=first["version_id"], chunk_id=old.id)
    assert not older["version"]["is_active"] and older["focus"]["start"] is not None


async def test_amendments_and_references_link_to_documents_in_the_corpus(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    base = await publish_new(service, pipeline, docx_bytes(tmp_path, "13/2026/TT-BTC"), metadata("13/2026/TT-BTC"))
    amending = docx_bytes(tmp_path, "14/2026/TT-BTC", {"Căn cứ Luật Thuế giá trị gia tăng mẫu;":
                                                       "Căn cứ Thông tư số 13/2026/TT-BTC và 99/2030/NĐ-CP;"})
    await publish_new(service, pipeline, amending, metadata("14/2026/TT-BTC"),
                      [RelationRequest(relation_type="amends", target_document_id=base["document_id"],
                                       effective_from=AMEND, affected_paths=("Điều 3",))])
    view = await service.reading(base["document_id"])
    marked = {b["path"]: b["amended_by"] for b in view["blocks"] if b["kind"] == "article"}
    assert [a["document_number"] for a in marked["Điều 3"]] == ["14/2026/TT-BTC"] and marked["Điều 4"] == []

    other = await service.list_documents(q="14/2026")
    view = await service.reading(other["items"][0]["document_id"])
    assert view["references"] == {"13/2026/TT-BTC": base["document_id"]}  # 99/2030/NĐ-CP is not in the corpus


async def test_unknown_document_version_or_file(session_factory, tmp_path):
    service, pipeline, storage = setup(session_factory)
    created = await publish_new(service, pipeline, docx_bytes(tmp_path, "15/2026/TT-BTC"), metadata("15/2026/TT-BTC"))
    other = await publish_new(service, pipeline, docx_bytes(tmp_path, "16/2026/TT-BTC"), metadata("16/2026/TT-BTC"))
    with pytest.raises(NotFound):
        await service.reading(created["document_id"], version_id=other["version_id"])
    with pytest.raises(NotFound):
        await service.original_file(created["document_id"], other["version_id"])
    async with session_factory() as session:
        key = (await session.get(LegalDocumentVersion, created["version_id"])).minio_key
    storage.objects.pop(key)
    with pytest.raises(NotFound):
        await service.original_file(created["document_id"], created["version_id"])
