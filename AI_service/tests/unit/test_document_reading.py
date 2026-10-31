"""Article-scoped reading copies cannot become blanket or historical aliases."""

from dataclasses import replace
from datetime import date

from app.config import Settings
from app.infrastructure.persistence.document_reading_links import reviewed_document_reading_links
from app.modules.tax_qa.domain.document_reading import content_digest, reading_targets, verified_reading_passages
from app.modules.tax_qa.retrieval import RetrievalService
from tests.unit.test_retrieval import chunk

DAY = date(2026, 10, 27)
SOURCE = "Điều 10. Một nguyên tắc có điều kiện."
LINK = {"original": "67/2025/QH15", "reading_copy": "113/VBHN-VPQH", "available_from": "2026-05-20",
        "reviewed_until": "2026-10-28", "unchanged_articles": {"Điều 10": content_digest(SOURCE)}}


def test_alias_is_scoped_to_reviewed_articles_dates_and_unambiguous_reference():
    question = "Theo Điều 10 Luật 67/2025/QH15?"
    targets = reading_targets(question, DAY, [LINK])
    assert [(t.document, t.path) for t in targets] == [("67/2025/QH15", "Điều 10"), ("113/VBHN-VPQH", "Điều 10")]
    for day in [date(2025, 10, 1), date(2026, 10, 28)]:
        assert len(reading_targets(question, day, [LINK])) == 1
    assert len(reading_targets("Điều 4 Luật 67/2025/QH15", DAY, [LINK])) == 1
    assert not reading_targets(question + " và Điều 9 Luật 48/2024/QH15", DAY, [LINK])


def test_content_change_invalidates_reviewed_copy_without_relabeling():
    target = reading_targets("Điều 10 Luật 67/2025/QH15", DAY, [LINK])
    p = replace(chunk("a"), document_number="113/VBHN-VPQH", structure_path="Điều 10", content=SOURCE)
    assert verified_reading_passages([p], target) == [p]
    assert not verified_reading_passages([replace(p, content=SOURCE + " Mới sửa đổi.")], target)
    assert p.document_number == "113/VBHN-VPQH"


def test_real_inventory_has_provenance_and_only_reviewed_paths():
    links = reviewed_document_reading_links()
    assert links[0]["source_urls"]
    assert set(links[0]["unchanged_articles"]) == {"Điều 9", "Điều 10", "Điều 17", "Điều 19"}


class Repo:
    document_reading_links = staticmethod(lambda: [LINK])

    def __init__(self):
        self.lookup_calls = 0
        self.article = replace(chunk("article", tokens=100), document_number="113/VBHN-VPQH",
                               structure_path="Điều 10", content=SOURCE)
        self.companion = replace(chunk("amendment", tokens=30), context_role="amendment")

    async def explanation_passages(self, targets, day):
        self.lookup_calls += 1
        return [self.article]

    async def legal_companions(self, chunks, day):
        return [self.companion]

    async def search(self, *args):
        return [chunk("generic")]

    async def referenced_search(self, targets, vector, day, model, top_k):
        return [replace(self.article, reading_copy_of="67/2025/QH15", score=0.7)]


async def test_requested_context_is_added_with_complete_companions_or_not_at_all():
    repo = Repo()
    service = RetrievalService(repo, None, settings=Settings(_env_file=None, tax_qa_statement_grounding_enabled=True))
    base = [chunk("base", tokens=50)]
    out = await service.augment_requested_articles(base, "Điều 10 Luật 67/2025/QH15", DAY, max_tokens=180)
    assert [p.chunk_id for p in out] == ["article", "base", "amendment"]
    assert out[0].document_number == "113/VBHN-VPQH" and out[0].reading_copy_of == "67/2025/QH15"
    assert out[0].context_role == "requested"
    assert await service.augment_requested_articles(base, "Điều 10 Luật 67/2025/QH15", DAY, max_tokens=179) == base
    repo.article = replace(repo.article, content=SOURCE + " Changed.")
    assert await service.augment_requested_articles(base, "Điều 10 Luật 67/2025/QH15", DAY, max_tokens=1000) == base


async def test_explicit_candidate_lane_reuses_embedding_and_bounded_pool():
    class Embedding:
        model_name = "fake"
        calls = 0

        async def embed_query(self, query):
            self.calls += 1
            return [1.0]

    embedder = Embedding()
    service = RetrievalService(Repo(), embedder,
                               settings=Settings(_env_file=None, tax_qa_statement_grounding_enabled=True))
    rows = await service.hybrid_search("Điều 10 Luật 67/2025/QH15", [], on_date=DAY, top_k=2)
    assert embedder.calls == 1 and len(rows) == 2
    assert rows[0].reading_copy_of == "67/2025/QH15" and rows[0].score == 0.7


async def test_no_implicit_full_document_expansion_without_article_number():
    repo = Repo()
    service = RetrievalService(repo, None, settings=Settings(_env_file=None, tax_qa_statement_grounding_enabled=True))
    assert await service.augment_requested_articles([], "Luật 67/2025/QH15 quy định gì?", DAY) == []
    assert repo.lookup_calls == 0
