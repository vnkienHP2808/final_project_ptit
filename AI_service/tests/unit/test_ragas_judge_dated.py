"""The dated faithfulness judge (việc 5): what the judge is told; no provider requests, no DB."""

import asyncio
from datetime import date
from types import SimpleNamespace

from tests.eval import ragas_judge
from tests.eval.ragas_judge_dated import (
    CLAIMS_SYSTEM_DATED,
    VERIFY_SYSTEM_DATED,
    choose,
    dated_header,
    preface,
)


def chunk(content, start=None, end=None):
    return SimpleNamespace(status="active", content=content, effective_from=start, effective_to=end)


def test_the_header_gives_the_validity_with_an_exclusive_end():
    head = dated_header("C1", "125/2020/NĐ-CP", "Điều 43", date(2020, 12, 5), date(2022, 1, 1))
    assert head == "[C1] 125/2020/NĐ-CP, Điều 43 (hiệu lực từ 05/12/2020, đến hết ngày trước 01/01/2022)"
    assert "chưa có ngày hết hiệu lực" in dated_header("C2", "310/2025/NĐ-CP", "Điều 1", date(2026, 1, 16), None)


def test_the_judge_is_told_the_question_and_the_asking_date():
    text = preface("Quên xuất hóa đơn bị phạt bao nhiêu?", date(2026, 10, 16))
    assert "Quên xuất hóa đơn bị phạt bao nhiêu?" in text and "NGÀY HỎI: 16/10/2026" in text


def test_the_prompts_add_dates_and_leave_out_missing_source_sentences():
    assert CLAIMS_SYSTEM_DATED.startswith(ragas_judge.CLAIMS_SYSTEM)
    assert "kho hoặc nguồn chưa có" in CLAIMS_SYSTEM_DATED
    assert "thời gian hiệu lực" in VERIFY_SYSTEM_DATED and "CÂU HỎI CỦA KHÁCH" in VERIFY_SYSTEM_DATED


def test_choose_takes_the_version_holding_the_quote_then_the_one_in_force():
    old = chunk("phạt từ 1.000.000 đồng", date(2020, 12, 5), date(2026, 1, 16))
    new = chunk("phạt từ 2.000.000 đồng", date(2026, 1, 16))
    assert choose([old, new], "phạt từ 1.000.000 đồng", date(2026, 10, 16)) is old
    assert choose([old, new], "", date(2026, 10, 16)) is new
    assert choose([], "x", date(2026, 10, 16)) is None


class FakeGateway:
    def __init__(self):
        self.calls = []

    async def structured_completion(self, route, system, user, schema, trace):
        self.calls.append((system, user))
        if schema is ragas_judge.Claims:
            return ragas_judge.Claims(claims=["Mức phạt 1–2 triệu đồng."])
        if schema is ragas_judge.Verdicts:
            verdict = ragas_judge.Verdict(claim="Mức phạt 1–2 triệu đồng.", supported=True)
            return ragas_judge.Verdicts(verdicts=[verdict])
        return ragas_judge.Generated(questions=[], noncommittal=False)


class FakeEmbedder:
    async def embed_batch(self, texts):
        return [[1.0, 0.0] for _ in texts]


def test_judge_one_with_defaults_sends_the_old_prompts_unchanged():
    gateway = FakeGateway()
    outcome = {"model": "agent", "question_id": "q", "answer": "Phạt 1–2 triệu [C1].", "citations": []}
    result = asyncio.run(ragas_judge.judge_one(gateway, FakeEmbedder(), outcome, "câu hỏi", passages=["[C1] x"]))
    assert gateway.calls[0][0] == ragas_judge.CLAIMS_SYSTEM
    expected_user = "ĐOẠN TRÍCH:\n[C1] x\n\nNHẬN ĐỊNH:\n- Mức phạt 1–2 triệu đồng."
    assert gateway.calls[1] == (ragas_judge.VERIFY_SYSTEM, expected_user)
    assert result["faithfulness"] == 1.0
