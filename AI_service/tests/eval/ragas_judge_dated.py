"""Faithfulness judge with dates (Kế hoạch sửa lỗi sau RAGAS 18-12, việc 5; Báo cáo 9.146).

The Bảng 3.7 judge (ragas_judge.judge_one with its defaults) sees only the cited passages: it does not know the day the
customer asks about, the question itself, or when each passage is in force, so a correct "this article was replaced on
16/01/2026" is marked unsupported, and "the store has no source for X" is counted as a legal claim. This judge gives it
the asking date, the question and each passage's validity, and leaves out claims that only say a source is missing or
advise asking an expert. Answer relevancy is unchanged.

Its scores are a separate column: the 18/12 scores of the old judge stay the baseline, and both runs are judged again
with this one to compare on the same scale (ragas_agent --dated-judge).
"""

from datetime import date

from sqlalchemy import select

from app.db import get_session_factory
from app.models.ai_tables import LegalChunk, LegalDocument
from app.services.embedding import EmbeddingService
from app.services.llm_gateway import LLMGateway
from tests.eval.agent_contexts import pick_version
from tests.eval.ragas_judge import CLAIMS_SYSTEM, judge_one
from tests.eval.smoke_generators import normalize

JUDGE_VERSION = "dated-v1"

CLAIMS_SYSTEM_DATED = CLAIMS_SYSTEM + (
    " Bỏ cả các câu chỉ nói kho hoặc nguồn chưa có, không tìm thấy văn bản, chưa đủ căn cứ, và các câu khuyên đối "
    "chiếu văn bản gốc, hỏi cơ quan thuế hay chuyên gia: đó không phải nhận định về luật."
)
VERIFY_SYSTEM_DATED = (
    "Bạn là giám khảo kiểm tra tính trung thực. Với từng nhận định, chỉ dựa vào CÂU HỎI CỦA KHÁCH, NGÀY HỎI và các "
    "ĐOẠN TRÍCH (không dùng kiến thức bên ngoài). Đầu mỗi đoạn trích ghi văn bản, vị trí và thời gian hiệu lực của "
    "đoạn đó. supported=true nếu nhận định (a) nhắc lại đúng dữ kiện trong câu hỏi của khách, hoặc (b) được các đoạn "
    "trích nêu trực tiếp, hoặc (c) suy ra chắc chắn từ câu hỏi và đoạn trích (kể cả phép tính số học đúng), hoặc (d) "
    "nói một quy định còn hay hết áp dụng vào một ngày, đúng với thời gian hiệu lực ghi ở đầu đoạn trích hoặc với "
    "nội dung sửa đổi, bãi bỏ mà một đoạn trích nêu. supported=false nếu không có căn cứ nào ở trên, mâu thuẫn với "
    "đoạn trích hoặc phải suy đoán thêm."
)


def validity(effective_from: date | None, effective_to: date | None) -> str:
    start = f"từ {effective_from:%d/%m/%Y}" if effective_from else "chưa rõ ngày bắt đầu"
    end = f"đến hết ngày trước {effective_to:%d/%m/%Y}" if effective_to else "chưa có ngày hết hiệu lực"
    return f"hiệu lực {start}, {end}"


def dated_header(label: str, document_number: str, structure_path: str, effective_from, effective_to) -> str:
    return f"[{label}] {document_number}, {structure_path} ({validity(effective_from, effective_to)})"


def preface(question: str, as_of: date) -> str:
    return f"CÂU HỎI CỦA KHÁCH:\n{question}\n\nNGÀY HỎI: {as_of:%d/%m/%Y}\n\n"


def choose(rows: list, quote: str, as_of: date):
    """The version that holds the cited quote; several or none hold it: the one in force on the asking date."""
    quoted = [r for r in rows if quote and quote in normalize(r.content)]
    if len(quoted) == 1:
        return quoted[0]
    return pick_version(quoted or rows, as_of) or (quoted or rows or [None])[0]


async def dated_passages(citations: list[dict], as_of: date) -> list[str]:
    out = []
    async with get_session_factory()() as session:
        for c in citations:
            rows = (
                await session.scalars(
                    select(LegalChunk)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(
                        LegalDocument.document_number == c["document_number"],
                        LegalChunk.structure_path == c["structure_path"],
                    )
                )
            ).all()
            chosen = choose(list(rows), normalize(c.get("quote") or ""), as_of)
            if chosen is None:
                out.append(f"[{c['label']}] {c['document_number']}, {c['structure_path']}\n{c.get('quote', '')}")
                continue
            head = dated_header(c["label"], c["document_number"], c["structure_path"], chosen.effective_from,
                                chosen.effective_to)
            out.append(f"{head}\n{chosen.content}")
    return out


async def judge_one_dated(
    gateway: LLMGateway, embedder: EmbeddingService, outcome: dict, question: str, as_of: date
) -> dict:
    passages = await dated_passages(outcome["citations"], as_of)
    result = await judge_one(
        gateway,
        embedder,
        outcome,
        question,
        passages=passages,
        preface=preface(question, as_of),
        claims_system=CLAIMS_SYSTEM_DATED,
        verify_system=VERIFY_SYSTEM_DATED,
    )
    return {**result, "judge_version": JUDGE_VERSION}
