"""RAGAS context precision / recall, re-implemented (no provider requests)."""

import pytest

from tests.conftest import FakeLLMGateway
from tests.eval.ragas_context import average_precision, judge_context, recall


def test_average_precision_rewards_useful_passages_ranked_first():
    assert average_precision([True, False, False]) == 1.0
    assert average_precision([False, False, True]) == pytest.approx(1 / 3)
    assert average_precision([True, False, True]) == pytest.approx((1 + 2 / 3) / 2)


def test_average_precision_none_useful_is_zero():
    assert average_precision([False, False]) == 0.0


def test_recall():
    assert recall([True, True, False, True]) == 0.75
    assert recall([]) is None


async def test_judge_context_scores_both_metrics():
    gateway = FakeLLMGateway({"judge": [
        {"verdicts": [{"passage": 1, "useful": False}, {"passage": 2, "useful": True}]},
        {"statements": [{"statement": "Áp dụng tỷ lệ 3%.", "attributed": True},
                        {"statement": "Tính trên doanh thu.", "attributed": False}]},
    ]})
    result = await judge_context(gateway, "Câu hỏi?", "Áp dụng tỷ lệ 3% trên doanh thu.", ["đoạn A", "đoạn B"], None)
    assert result["useful"] == [False, True]
    assert result["context_precision"] == 0.5
    assert result["context_recall"] == 0.5
    assert result["unattributed"] == ["Tính trên doanh thu."]
    assert "[2] đoạn B" in gateway.calls[0]["user"]


async def test_precision_rejects_missing_verdict():
    gateway = FakeLLMGateway({"judge": [{"verdicts": [{"passage": 1, "useful": True}]}]})
    with pytest.raises(ValueError, match="every passage"):
        await judge_context(gateway, "Q?", "Ref.", ["a", "b"], None)
