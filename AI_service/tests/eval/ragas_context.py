"""RAGAS context precision and context recall, re-implemented from the RAGAS definitions (the `ragas` package is not a
dependency), for the agent flow on golden_qa (plan docs/plans/2026-12-06-ragas-agent-golden.md).

- context precision = mean of precision@k over the ranks k of passages the judge finds useful for reaching the
  reference answer, divided by the number of useful passages (0 when none is useful).
- context recall    = reference-answer statements the passages support / reference-answer statements.
"""

from pydantic import BaseModel


class PassageVerdict(BaseModel):
    passage: int
    useful: bool


class PassageVerdicts(BaseModel):
    verdicts: list[PassageVerdict]


class Attribution(BaseModel):
    statement: str
    attributed: bool


class Attributions(BaseModel):
    statements: list[Attribution]


PRECISION_SYSTEM = (
    "Bạn là giám khảo đánh giá ngữ cảnh truy hồi. Cho CÂU HỎI, CÂU TRẢ LỜI MẪU và các ĐOẠN đánh số [1], [2], ... "
    "Với TỪNG đoạn, useful=true nếu đoạn đó chứa thông tin giúp đi tới câu trả lời mẫu (giúp một phần cũng tính), "
    "useful=false nếu không. Trả đúng một verdict cho mỗi số đoạn, theo thứ tự, không bỏ đoạn nào."
)
RECALL_SYSTEM = (
    "Bạn là giám khảo đánh giá ngữ cảnh truy hồi. Tách CÂU TRẢ LỜI MẪU thành các nhận định đơn lẻ, mỗi nhận định chỉ "
    "chứa MỘT thông tin. Với từng nhận định, attributed=true nếu các ĐOẠN nêu trực tiếp hoặc suy ra chắc chắn được "
    "nhận định đó, false nếu không. Chỉ dựa vào các đoạn, không dùng kiến thức bên ngoài."
)


def average_precision(useful: list[bool]) -> float:
    hits, total = 0, 0.0
    for k, is_useful in enumerate(useful, 1):
        if is_useful:
            hits += 1
            total += hits / k
    return total / hits if hits else 0.0


def recall(attributed: list[bool]) -> float | None:
    return sum(attributed) / len(attributed) if attributed else None


def numbered(contexts: list[str]) -> str:
    return "\n\n".join(f"[{i}] {text}" for i, text in enumerate(contexts, 1))


async def judge_context(gateway, question: str, reference: str, contexts: list[str], trace) -> dict:
    passages = numbered(contexts)
    precision_user = f"CÂU HỎI:\n{question}\n\nCÂU TRẢ LỜI MẪU:\n{reference}\n\nĐOẠN:\n{passages}"
    verdicts = (await gateway.structured_completion("judge", PRECISION_SYSTEM, precision_user, PassageVerdicts,
                                                     trace)).verdicts
    by_passage = {v.passage: v.useful for v in verdicts}
    if sorted(by_passage) != list(range(1, len(contexts) + 1)):
        raise ValueError(f"precision verdicts do not cover every passage: {sorted(by_passage)} of {len(contexts)}")
    useful = [by_passage[i] for i in range(1, len(contexts) + 1)]
    recall_user = f"CÂU TRẢ LỜI MẪU:\n{reference}\n\nĐOẠN:\n{passages}"
    statements = (await gateway.structured_completion("judge", RECALL_SYSTEM, recall_user, Attributions,
                                                       trace)).statements
    attributed = [s.attributed for s in statements]
    return {
        "useful": useful,
        "context_precision": average_precision(useful),
        "reference_statements": len(attributed),
        "attributed": sum(attributed),
        "context_recall": recall(attributed),
        "unattributed": [s.statement for s in statements if not s.attributed],
    }
