from datetime import date

from app.config import Settings
from app.modules.tax_qa.domain.forms import FormLookup, form_lookup, rank_forms
from app.modules.tax_qa.retrieval import RetrievalService
from tests.unit.test_tax_qa_graph import retrieved


def test_inventory_records_expand_search_terms_without_returning_a_mandatory_checklist():
    lookup = form_lookup("Hồ sơ chứng minh giá vốn theo bình quân?", [])
    assert "phiếu nhập kho" in lookup.terms and "phiếu xuất kho" in lookup.terms
    assert not lookup.documents
    assert not form_lookup("Chào em", []).terms


def test_explicit_regime_is_respected_but_not_inferred_from_supermarket():
    assert form_lookup("Hồ sơ giá vốn theo TT133", []).documents == ("133/2016/TT-BTC",)
    assert form_lookup("Thông tư số 99: phiếu nhập kho", []).documents == ("99/2025/TT-BTC",)
    assert not form_lookup("Siêu thị cần phiếu nhập kho", []).documents


def test_named_form_heading_wins_over_incidental_reference_and_spaced_codes_match():
    incidental = retrieved("other", 0.9, content="Biểu mẫu khác có nhắc phiếu nhập kho ở phần hướng dẫn.")
    named = retrieved("named", 0, content="Phụ lục I\nPHIẾU NHẬP KHO\n(Mẫu số 01 - VT)\nHướng dẫn lập phiếu.")
    assert rank_forms([incidental, named], FormLookup(("phiếu nhập kho",)), 1) == [named]
    assert rank_forms([named], FormLookup(("01-VT",)), 1) == [named]


async def test_form_append_keeps_normative_context_and_never_exceeds_budget():
    seed = retrieved("rule", 0.8)
    seed.token_count = 80
    form = retrieved("form", 0)
    form.token_count = 30
    amendment = retrieved("amendment", 0)
    amendment.token_count = 10

    class Repository:
        async def form_search(self, lookup, day, top_k):
            assert lookup.terms and day == date(2026, 10, 26)
            return [form]

        async def legal_companions(self, chunks, day):
            return [amendment]

    service = RetrievalService(Repository(), None, settings=Settings(_env_file=None))
    assert await service.augment_forms([seed], "Mẫu phiếu nhập kho", [], date(2026, 10, 26), 119) == [seed]
    assert await service.augment_forms([seed], "Mẫu phiếu nhập kho", [], date(2026, 10, 26), 120) == [
        seed,
        form,
        amendment,
    ]


async def test_referenced_form_code_is_bound_to_its_source_not_another_document_with_the_same_code():
    seed = retrieved("rule", 0.8, content="Hồ sơ dùng Mẫu số 02/TNDN ban hành kèm theo văn bản này.")
    seed.document_number, seed.document_type = "CURRENT-DOC", "thong_tu"
    form = retrieved("form", 0, content="Mẫu số 02/TNDN: bảng kê theo văn bản hiện hành.")

    class Repository:
        async def form_search(self, lookup, day, top_k):
            assert lookup.terms == ("02/tndn",) and lookup.documents == ("CURRENT-DOC",)
            return [form]

        async def legal_companions(self, chunks, day):
            return []

    result = await RetrievalService(Repository(), None).augment_forms([seed], "Cần hồ sơ gì?", [], max_tokens=6000)
    assert result == [seed, form]
