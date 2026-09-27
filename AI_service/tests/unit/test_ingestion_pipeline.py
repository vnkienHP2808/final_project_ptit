from pathlib import Path

from app.services.ingestion.pipeline import TagResult, guess_tax_types, prepare_chunks, tag_tax_types
from app.services.llm_gateway import LLMUnavailableError

FIXTURES = Path(__file__).parent.parent / "fixtures"
SAMPLE = (FIXTURES / "sample_thong_tu.txt").read_text(encoding="utf-8")


def test_prepare_chunks_returns_parents_and_children_with_parent_first_order() -> None:
    prepared = prepare_chunks(SAMPLE, min_tokens=500, max_tokens=1000)
    levels = [c.level for c in prepared.chunks]
    assert levels.count("dieu") == 5
    seen: set[str] = set()
    for chunk in prepared.chunks:
        if chunk.parent_key:
            assert chunk.parent_key in seen, "parent must precede its children for FK-safe inserts"
        seen.add(chunk.key)
    assert prepared.headings[:2] == ["Điều 1. Phạm vi điều chỉnh", "Điều 2. Đối tượng áp dụng"]


def test_guess_tax_types_from_keywords() -> None:
    assert guess_tax_types("Hướng dẫn thuế giá trị gia tăng") == ["VAT"]
    assert set(guess_tax_types("thuế thu nhập doanh nghiệp và thuế thu nhập cá nhân")) == {"CIT", "PIT"}
    assert guess_tax_types("quy định chung về quản lý") == ["OTHER"]


class _Gateway:
    def __init__(self, result=None, error: Exception | None = None) -> None:
        self.result, self.error, self.calls = result, error, 0

    async def structured_completion(self, task, system, user, schema, **kwargs):
        self.calls += 1
        assert task == "tag_document"
        if self.error:
            raise self.error
        return self.result


async def test_tag_tax_types_uses_llm_and_normalizes() -> None:
    gateway = _Gateway(TagResult(tax_types=["vat", "VAT", "PIT"]))
    assert await tag_tax_types(gateway, "Thông tư", ["Điều 1. Phạm vi"]) == ["PIT", "VAT"]


async def test_tag_tax_types_falls_back_to_keywords_when_llm_unavailable() -> None:
    gateway = _Gateway(error=LLMUnavailableError("down"))
    result = await tag_tax_types(gateway, "Thông tư hướng dẫn thuế giá trị gia tăng", [])
    assert result == ["VAT"]
    assert gateway.calls == 1


async def test_tag_tax_types_without_gateway_uses_keywords() -> None:
    assert await tag_tax_types(None, "thuế thu nhập cá nhân", []) == ["PIT"]
