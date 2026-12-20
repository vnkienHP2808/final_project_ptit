"""Synthetic laws: regression checks independent of the consumed golden test."""

from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.config import Settings
from app.infrastructure.persistence.chunk_repository import as_passage
from app.modules.tax_qa.domain.amendments import amended_by, amendment_targets, select_amendments
from app.modules.tax_qa.retrieval import RetrievalService
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.law_tools import case_passages
from app.modules.tax_qa.workflows.nodes.common import AMENDED_NOTE, format_context
from app.modules.tax_qa.workflows.schemas import AnswerResult, SupportResult
from app.shared.errors import IncompleteLegalContext, RetrievalError
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, deps, request, retrieved


@pytest.mark.parametrize(
    "text",
    [
        "Điều 1. Sửa đổi quy định\n1. Thay thế cụm từ A thành B tại Điều 8, Điều 9.",
        "Điều 3. Điều khoản chuyển tiếp\n1. Hồ sơ trước ngày có hiệu lực tiếp tục xử lý.",
        "1. Sửa đổi Điều 8, 9 như sau: ...",
        "1. Sửa đổi các Điều 8 đến 12 như sau: ...",
    ],
)
def test_uncertain_global_or_transitional_scope_is_never_discarded(text):
    passage = replace(retrieved("amend", 0.1), content=text)
    assert amendment_targets(text) is None
    assert select_amendments([passage], {"Điều 99 > Khoản 2"}) == [passage]


def test_scope_uses_amendment_command_not_article_numbers_inside_quoted_rule():
    text = "Điều 1. Sửa đổi văn bản\n1. Sửa đổi khoản 2 Điều 8 như sau:\n“Tuân thủ Điều 99.”"
    passage = replace(retrieved("amend", 0.1), content=text)
    assert amendment_targets(text) == {"8"}
    assert select_amendments([passage], {"Điều 99"}) == []
    assert select_amendments([passage], {"Điều 8 > Khoản 3"}) == [passage]


def test_combined_amendment_chunk_keeps_all_target_articles():
    assert amendment_targets("1. Sửa đổi Điều 8 như sau:\nA\n2. Bổ sung Điều 9 như sau:\nB") == {"8", "9"}


def test_foreign_law_heading_and_split_fragment_do_not_expand_unrelated_articles():
    first = replace(
        retrieved("a", 0.0),
        structure_path="Điều 1 > Khoản 1 (phần 1/2)",
        content="Điều 1. Sửa đổi Nghị định số 77/2030/NĐ-CP\n1. Sửa đổi Điều 8 như sau:\nA",
    )
    second = replace(
        first,
        chunk_id="b",
        structure_path="Điều 1 > Khoản 1 (phần 2/2)",
        content="Điều 1. Sửa đổi Nghị định số 77/2030/NĐ-CP\nPhần tiếp theo của cùng khoản sửa đổi.",
    )
    assert select_amendments([first, second], {"Điều 99"}, "77/2030/NĐ-CP") == []
    assert select_amendments([first, second], {"Điều 8"}, "77/2030/NĐ-CP") == [first, second]
    assert select_amendments([first, second], {"Điều 8"}, "88/2030/NĐ-CP") == []


def test_article_heading_itself_can_name_amendment_target():
    assert amendment_targets("Điều 1. Sửa đổi, bổ sung khoản 2 Điều 9\n“Mức mới là 37.”") == {"9"}


def test_article_reference_inside_unscoped_continuation_cannot_be_mistaken_for_amendment_scope():
    assert amendment_targets("Điều 1. Sửa đổi một số quy định\nPhần tiếp tục có dẫn Điều 99.") is None


def test_passage_metadata_uses_intersection_of_document_and_clause_validity():
    document = SimpleNamespace(
        id="doc",
        document_number="SYNTHETIC",
        title="Synthetic",
        effective_from=date(2031, 1, 1),
        effective_to=date(2032, 1, 1),
    )
    clause = SimpleNamespace(
        id="chunk",
        structure_path="Điều 8",
        content="Synthetic clause",
        token_count=20,
        parent_chunk_id=None,
        effective_from=date(2030, 1, 1),
        effective_to=date(2033, 1, 1),
    )
    passage = as_passage(clause, document)
    assert (passage.effective_from, passage.effective_to) == ("2031-01-01", "2032-01-01")


async def test_amendment_budget_is_reserved_before_optional_parent_expansion():
    child = replace(retrieved("base", 0.8), parent_chunk_id="parent", token_count=100)
    amendment = replace(retrieved("amend", 0.0), token_count=80, context_role="amendment")
    parent = replace(child, chunk_id="parent", parent_chunk_id=None, token_count=200)
    repository = SimpleNamespace(
        legal_companions=AsyncMock(return_value=[amendment]), parents=AsyncMock(return_value={"parent": parent})
    )
    service = RetrievalService(repository, None, settings=Settings(_env_file=None))
    when = date(2031, 4, 2)
    result = await service.expand_context([child], 250, on_date=when)
    assert [c.chunk_id for c in result] == ["base", "amend"]
    repository.parents.assert_awaited_once_with({"parent"}, when)
    repository.legal_companions.assert_awaited_once_with([child], when)
    with pytest.raises(IncompleteLegalContext, match="budget"):
        await service.expand_context([child], 179, on_date=when)


async def test_first_parent_does_not_displace_later_required_seed():
    first = replace(retrieved("first", 0.8), parent_chunk_id="p", token_count=50)
    second = replace(retrieved("second", 0.7), token_count=70)
    repository = SimpleNamespace(
        legal_companions=AsyncMock(return_value=[]),
        parents=AsyncMock(return_value={"p": replace(first, chunk_id="p", token_count=130)}),
    )
    result = await RetrievalService(repository, None).expand_context([first, second], 150)
    assert [c.chunk_id for c in result] == ["first", "second"]


async def test_lower_ranked_seed_is_omitted_when_its_complete_closure_would_overflow():
    first = replace(retrieved("first", 0.9), token_count=100)
    second = replace(retrieved("second", 0.6), token_count=80)
    first_policy = replace(retrieved("first-policy", 0.0), token_count=20, context_role="policy")
    second_policy = replace(retrieved("second-policy", 0.0), token_count=100, context_role="policy")

    async def companions(seeds, _on_date):
        result = []
        if first in seeds:
            result.append(first_policy)
        if second in seeds:
            result.append(second_policy)
        return result

    repository = SimpleNamespace(legal_companions=AsyncMock(side_effect=companions), parents=AsyncMock(return_value={}))
    result = await RetrievalService(repository, None).expand_context([first, second], 250)
    assert [c.chunk_id for c in result] == ["first", "first-policy"]


async def test_parent_cannot_be_added_after_its_child_was_already_included():
    first = replace(retrieved("first", 0.8), parent_chunk_id="p", token_count=50)
    second = replace(retrieved("second", 0.7), parent_chunk_id="p", token_count=50)
    repository = SimpleNamespace(
        legal_companions=AsyncMock(return_value=[]),
        parents=AsyncMock(return_value={"p": replace(first, chunk_id="p", token_count=130)}),
    )
    result = await RetrievalService(repository, None).expand_context([first, second], 180)
    assert [c.chunk_id for c in result] == ["p"]
    result = await RetrievalService(repository, None).expand_context([first, second], 160)
    assert [c.chunk_id for c in result] == ["first", "second"]


@pytest.mark.parametrize(
    "error,status",
    [
        (IncompleteLegalContext("budget"), "insufficient_evidence"),
        (RetrievalError("unavailable"), "error"),
    ],
)
async def test_context_failure_stops_before_generation(error, status):
    gateway = base_gateway()
    retrieval = FakeRetrieval([retrieved("base", 0.8)])
    retrieval.expand_context = AsyncMock(side_effect=error)
    result = await run_tax_qa(request(), deps(gateway, retrieval))
    assert result["status"] == status and result["citations"] == []
    assert not any(c["task"] in {"answer", "verify", "missing_info"} for c in gateway.calls)
    if status == "insufficient_evidence":
        assert result["needs_expert"] is True


def conflict_setup(quote="Mức mới là 37 đơn vị.", label="C2", claim_id=1):
    old = replace(retrieved("old", 0.8), content="Mức cũ là 23 đơn vị.")
    new = replace(retrieved("new", 0.0), content="Mức mới là 37 đơn vị.", context_role="amendment")
    answer = AnswerResult(
        answer="Áp dụng mức 23 đơn vị [C1].", confidence=1, citations=[{"label": "C1", "quote": old.content}]
    )
    verdict = SupportResult(
        checked_claims=[1],
        source_conflicts=[{"claim_id": claim_id, "label": label, "quote": quote, "reason": "Mức cũ đã được sửa đổi"}],
    )
    return old, new, answer, verdict


async def test_uncited_amendment_conflict_blocks_high_confidence_old_rule_after_retry():
    old, new, answer, verdict = conflict_setup()
    gateway = base_gateway(answer=[answer, answer.model_copy()], verify=verdict)
    result = await run_tax_qa(request(), deps(gateway, FakeRetrieval([old, new])))
    assert result["status"] == "insufficient_evidence" and result["needs_expert"] is True
    assert "23 đơn vị" not in result["answer"] and not result["citations"]
    assert result["confidence"] <= 0.3


@pytest.mark.parametrize("updates", [{"quote": "Nguồn không có câu này"}, {"label": "C99"}, {"claim_id": 99}])
async def test_invented_conflict_evidence_cannot_be_treated_as_verified(updates):
    old, new, answer, verdict = conflict_setup(**updates)
    result = await run_tax_qa(
        request(), deps(base_gateway(answer=[answer, answer.model_copy()], verify=verdict), FakeRetrieval([old, new]))
    )
    assert result["status"] == "error" and result["error_code"] == "verification_unavailable"
    assert not result["needs_expert"] and not result["citations"]
    assert result["citation_check"]["support_error"] is True


async def test_missing_condition_from_uncited_source_is_passed_to_retry():
    old, new, answer, _ = conflict_setup()
    exception = "Chỉ áp dụng khi đã đăng ký trước ngày bắt đầu hoạt động."
    new.content = exception
    gateway = base_gateway(
        answer=[answer, answer.model_copy()], verify={"checked_claims": [1], "omitted_exceptions": [exception]}
    )
    await run_tax_qa(request(), deps(gateway, FakeRetrieval([old, new])))
    prompts = [c["user"] for c in gateway.calls if c["task"] == "answer"]
    assert len(prompts) == 2 and exception in prompts[1]


async def test_an_amendment_already_held_takes_no_room_a_second_time():
    base = replace(retrieved("base", 0.8), token_count=40)
    amendment = replace(retrieved("amend", 0.0), token_count=80, context_role="amendment")
    repository = SimpleNamespace(legal_companions=AsyncMock(return_value=[amendment]),
                                 parents=AsyncMock(return_value={}))
    service = RetrievalService(repository, None, settings=Settings(_env_file=None))
    service.passages_by_id = AsyncMock(return_value=[base])
    when = date(2031, 4, 2)
    assert await case_passages(service, ["base"], when, 50) == ([], "budget")
    passages, why = await case_passages(service, ["base"], when, 50, {"amend"})
    assert ([p.chunk_id for p in passages], why) == (["base"], "")
    assert await case_passages(service, ["base"], when, 30, {"amend"}) == ([], "budget")  # the new part still counts


# 18/12 g2_034: the old article beside the decree that replaces part of it, unmarked; the answer quoted the old clause.
OLD_24 = {"label": "C20", "document_number": "125/2020/NĐ-CP", "structure_path": "Điều 24", "document_title": "Xử phạt",
          "content": "Điều 24. Xử phạt hành vi vi phạm quy định về lập hóa đơn\n6. Biện pháp khắc phục hậu quả: "
                     "Buộc lập hóa đơn khi người mua có yêu cầu."}
NEW_24 = {"label": "C25", "document_number": "310/2025/NĐ-CP", "structure_path": "Điều 1 > Khoản 14 > Điểm c",
          "document_title": "Sửa đổi",
          "content": "Điều 1. Sửa đổi, bổ sung một số điều của Nghị định số 125/2020/NĐ-CP ngày 19 tháng 10 năm 2020\n"
                     "14. Sửa đổi, bổ sung khoản 2, khoản 3 và khoản 6 Điều 24 như sau:\n"
                     "c) Sửa đổi, bổ sung khoản 6 như sau: “6. Biện pháp khắc phục hậu quả: Buộc lập hóa đơn theo "
                     "quy định đối với hành vi quy định tại khoản 3 Điều 24 này.”"}


def test_an_old_article_is_marked_by_the_amending_passage_beside_it():
    other_article = {**OLD_24, "label": "C2", "structure_path": "Điều 25"}
    other_law = {**OLD_24, "label": "C3", "document_number": "123/2020/NĐ-CP"}
    marks = amended_by([OLD_24, NEW_24, other_article, other_law])
    assert marks == {"C20": ["C25"]}
    assert amended_by([OLD_24]) == {}  # nothing amends it in this context
    unclear = {**NEW_24, "content": "Điều 1. Sửa đổi một số điều\nThay cụm từ “thanh tra thuế” bằng “thanh tra”."}
    assert amended_by([OLD_24, unclear]) == {}  # an uncertain scope marks nothing


def test_the_context_tells_the_model_the_old_article_was_amended():
    text = format_context([OLD_24, NEW_24])
    old_block = text.split("[C25]")[0]
    assert AMENDED_NOTE.format(labels="C25") in old_block
    assert "ĐÃ CÓ VĂN BẢN SỬA ĐỔI" not in text.split("[C25]")[1]
    assert "ĐÃ CÓ VĂN BẢN SỬA ĐỔI" not in format_context([OLD_24])
