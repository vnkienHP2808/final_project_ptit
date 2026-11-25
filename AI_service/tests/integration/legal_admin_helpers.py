"""Shared setup for legal corpus admin tests: documents from the fixture, the admin service, a stage pipeline."""

import re
from datetime import date, timedelta
from functools import partial
from pathlib import Path

from fakeredis import aioredis as fakeredis_aio

from app.config import Settings
from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork
from app.modules.ingestion.admin_service import LegalAdminService
from app.modules.ingestion.ports import Actor
from app.services.ingestion.pipeline import IngestionPipeline, TagResult
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService, FakeLLMGateway

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample_thong_tu.txt"
REVIEWER = Actor(7, ("TAX_REVIEWER",))
OWNER = Actor(8, ("OWNER",))
CLAUSE = "1. Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu."
CHANGED_CLAUSE = "1. Thuế suất 0% áp dụng đối với hàng hóa xuất khẩu và dịch vụ xuất khẩu."
# Dates relative to the day the tests run: nothing depends on the wall clock being past a fixed date.
TODAY = date.today()
START = TODAY - timedelta(days=400)  # default effective_from of test documents
BEFORE_SWITCH = TODAY - timedelta(days=200)
AMEND = TODAY - timedelta(days=150)
SWITCH = TODAY - timedelta(days=100)  # a replacement takes effect
REPEAL = TODAY - timedelta(days=50)


def metadata(number: str, effective_from: date | None = START, **extra) -> dict:
    return {
        "document_number": number,
        "title": f"Thông tư {number} hướng dẫn thuế giá trị gia tăng",
        "document_type": "thong_tu",
        "effective_from": effective_from,
        **extra,
    }


def docx_bytes(tmp_path: Path, number: str, replacements: dict[str, str] | None = None) -> bytes:
    """The fixture as a DOCX; the document number line makes every document's file (and hash) distinct."""
    from docx import Document

    text = FIXTURE.read_text(encoding="utf-8").replace("Số: 99/2099/TT-TEST", f"Số: {number}")
    for old, new in (replacements or {}).items():
        assert old in text, old
        text = text.replace(old, new)
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    path = tmp_path / (re.sub(r"\W", "_", number) + ".docx")
    document.save(path)
    return path.read_bytes()


def make_service(session_factory, storage, events=None, redis=None, max_bytes: int = 5_000_000):
    redis = redis or fakeredis_aio.FakeRedis(decode_responses=True)
    return LegalAdminService(partial(SqlAlchemyLegalAdminUnitOfWork, session_factory, redis), storage, events,
                             max_bytes)


def make_pipeline(session_factory, storage, embedder=None) -> IngestionPipeline:
    return IngestionPipeline(
        session_factory,
        embedder or FakeEmbeddingService(),
        FakeLLMGateway({"tag_document": TagResult(tax_types=["VAT"])}),
        storage.downloader(),
        None,
        Settings(_env_file=None, chunk_min_tokens=500, chunk_max_tokens=1000),
    )


async def stage(pipeline: IngestionPipeline, created: dict) -> dict:
    return await pipeline.run(created["document_id"], mode="stage", version_id=created["version_id"])


async def search(session_factory, on_date: date | None = None):
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    return await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"], on_date=on_date)


async def publish_new(service, pipeline, content: bytes, meta: dict, relations=(), actor=REVIEWER) -> dict:
    created = await service.upload(actor, "law.docx", content, meta, list(relations))
    await stage(pipeline, created)
    await service.publish(actor, created["document_id"], created["version_id"], None)
    return created


async def new_version(service, pipeline, document_id: str, content: bytes, changes: dict | None = None,
                      relations=None, actor=REVIEWER) -> dict:
    created = await service.upload_version(actor, document_id, "law-v.docx", content, changes or {}, relations)
    await stage(pipeline, created)
    return created
