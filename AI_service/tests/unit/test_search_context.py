"""Search alternatives and optional article context use no benchmark IDs or legal outcomes."""

from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.config import Settings
from app.modules.tax_qa.domain.search_terms import legal_search_terms
from app.modules.tax_qa.retrieval import RetrievalService
from tests.unit.test_retrieval import chunk


def test_action_terms_preserve_user_keywords_with_a_bounded_deduplicated_list():
    terms = legal_search_terms("Ấn định thuế theo tỷ lệ trên doanh thu", ["sổ kế toán", "ấn định thuế", "", "hồ sơ"])
    # no phrase is added from the rest of the question (the rule for this one question went 11/12, Báo cáo 9.122)
    assert terms == ["ấn định thuế", "sổ kế toán", "hồ sơ"]
    assert len(legal_search_terms("ấn định thuế", [str(i) for i in range(8)])) == 5


@pytest.mark.parametrize("invoice", ["hóa đơn", "hoá đơn", "hoa đơn"])
def test_invoice_timing_alternatives_only_retrieve_and_do_not_add_a_rule(invoice):
    terms = legal_search_terms(f"Khi nhận tạm ứng phải lập {invoice} lúc nào?", ["tạm ứng"])
    assert terms == ["thời điểm lập hóa đơn", "tạm ứng"]  # "thu tiền trước" went 11/12 (Báo cáo 9.122)


def test_unrelated_question_has_no_invented_action_or_date_terms():
    assert legal_search_terms("Hồ sơ hoàn thuế năm 2031", ["hoàn thuế"]) == ["hoàn thuế"]
    assert legal_search_terms("Mã hóa đơn là gì?", ["mã hóa đơn"]) == ["mã hóa đơn"]


@pytest.mark.parametrize("budget,expected", [(100, ["seed", "general", "amend"]), (70, ["seed", "amend"])])
async def test_preamble_uses_only_space_left_after_seeds_and_mandatory_amendments(budget, expected):
    seed = chunk("seed", tokens=40, parent="parent")
    repo = SimpleNamespace(
        legal_companions=AsyncMock(return_value=[chunk("amend", tokens=30)]),
        parents=AsyncMock(return_value={"parent": chunk("parent", tokens=500)}),
        article_preambles=AsyncMock(return_value={"parent": chunk("general", tokens=25)}),
    )
    service = RetrievalService(repo, None, settings=Settings(_env_file=None))
    result = await service.expand_context([seed], max_tokens=budget, on_date=date(2031, 1, 1))
    assert [c.chunk_id for c in result] == expected
    repo.article_preambles.assert_awaited_once_with({"parent"}, date(2031, 1, 1))
    assert sum(c.token_count for c in result) <= budget


async def test_preamble_already_present_is_not_duplicated():
    seed = chunk("seed", tokens=40, parent="parent")
    repo = SimpleNamespace(
        legal_companions=AsyncMock(return_value=[]),
        parents=AsyncMock(return_value={"parent": chunk("parent", tokens=500)}),
        article_preambles=AsyncMock(return_value={"parent": seed}),
    )
    result = await RetrievalService(repo, None).expand_context([seed], max_tokens=100)
    assert [c.chunk_id for c in result] == ["seed"]


@pytest.mark.parametrize("scores", [[0.2], [0.2, float("nan")], [float("inf"), 0.2]])
async def test_invalid_reranker_output_keeps_fused_order_and_cosine(scores):
    ranker = SimpleNamespace(score=AsyncMock(return_value=scores))
    candidates = [chunk("a", score=0.3), chunk("b", score=0.8)]
    assert await RetrievalService(None, None, ranker).rerank("q", candidates) == candidates


async def test_explicit_action_survives_background_matches_even_after_cross_encoder_ranking():
    background = chunk("background", score=0.8)
    action = replace(chunk("action", score=0.4), content="Điều 77. Ấn định thuế\nQuy định tổng hợp.")
    ranker = SimpleNamespace(score=AsyncMock(return_value=[0.9, 0.1]))
    service = RetrievalService(None, None, ranker)
    selected = await service.rerank("doanh nghiệp sổ kế toán ấn định thuế", [background, action], top_k=1)
    assert selected[0].chunk_id == "action" and selected[0].score == 0.4
    assert selected[0].rerank_score == 0.1  # neither scale was falsified
    assert (await service.rerank("sổ kế toán", [background, action], top_k=1))[0].chunk_id == "background"
