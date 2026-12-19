"""RAGAS-style judging (faithfulness + answer relevancy) of the stored answers of `compare_generators`.

    uv run --no-sync python -m tests.eval.ragas_judge [--judge anthropic/claude-sonnet-4.5] [--budget 1.5]

Re-implemented from the RAGAS definitions (the `ragas` package is not a dependency):
- faithfulness      = supported claims / claims. The judge splits the answer into atomic claims, then checks each
                      one against the passages the answer cites (full chunk text from the database).
- answer relevancy  = mean cosine(question, N questions the judge generates from the answer) with the local
                      embedding model; an answer the judge flags as non-committal scores 0.
Refusals and clarifications have nothing to ground, so they are skipped (reported as `n_skipped`).
Resumable: judged (model, question) pairs in `results/ragas_dev.json` are skipped; stops when `--budget` is spent.
"""

import argparse
import asyncio
import json
import math
from datetime import date
from pathlib import Path
from statistics import fmean

from pydantic import BaseModel
from sqlalchemy import select

from app.config import get_settings
from app.db import get_session_factory
from app.models.ai_tables import LegalChunk, LegalDocument
from app.services.embedding import EmbeddingService
from app.services.llm_gateway import LLMGateway, ModelRoute
from app.tracing import TraceContext
from tests.eval.compare_generators import is_refusal, load_rows
from tests.eval.retrieval_metrics import bootstrap_ci
from tests.eval.smoke_generators import normalize

HERE = Path(__file__).parent
SOURCE = HERE / "results" / "compare_generators_dev.json"
RESULTS = HERE / "results"
OUT = RESULTS / "ragas_dev.json"
SCORES = RESULTS / "ragas_dev_scores.json"
N_QUESTIONS = 3


class Claims(BaseModel):
    claims: list[str]


class Verdict(BaseModel):
    claim: str
    supported: bool


class Verdicts(BaseModel):
    verdicts: list[Verdict]


class Generated(BaseModel):
    questions: list[str]
    noncommittal: bool


CLAIMS_SYSTEM = (
    "Bạn tách một câu trả lời thành các nhận định đơn lẻ. Mỗi nhận định là một câu khẳng định đầy đủ, độc lập, "
    "chỉ chứa MỘT thông tin (số liệu, điều kiện, mức thuế, thời hạn...). Bỏ mã trích dẫn dạng [C1], bỏ câu chào, "
    "câu dẫn dắt và lời khuyên chung chung. Chỉ dùng thông tin có trong câu trả lời, không thêm gì."
)
VERIFY_SYSTEM = (
    "Bạn là giám khảo kiểm tra tính trung thực. Với từng nhận định, chỉ dựa vào các ĐOẠN TRÍCH và THÔNG TIN NGƯỜI "
    "DÙNG (không dùng kiến thức bên ngoài). supported=true nếu nhận định (a) nhắc lại đúng dữ kiện người dùng đã "
    "nêu, hoặc (b) được các đoạn trích nêu trực tiếp, hoặc (c) suy ra chắc chắn từ dữ kiện người dùng và đoạn trích "
    "(kể cả phép tính số học đúng). supported=false nếu đoạn trích không nêu, mâu thuẫn hoặc phải suy đoán thêm."
)
RELEVANCY_SYSTEM = (
    f"Bạn đọc một câu trả lời và viết lại {N_QUESTIONS} câu hỏi khác nhau mà câu trả lời này có thể đang trả lời "
    "(tiếng Việt, đầy đủ ý, không nhắc tới mã trích dẫn). Đặt noncommittal=true nếu câu trả lời né tránh, "
    "từ chối, nói không biết hoặc chỉ hỏi lại; ngược lại false."
)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def load_store() -> list[dict]:
    return json.loads(OUT.read_text(encoding="utf-8"))["judged"] if OUT.exists() else []


def save(judged: list[dict], judge: str) -> None:
    OUT.write_text(
        json.dumps(
            {"run_at": date.today().isoformat(), "judge": judge, "judged": judged}, ensure_ascii=False, indent=1
        ),
        encoding="utf-8",
    )


async def cited_passages(citations: list[dict]) -> list[str]:
    """Full text of each cited chunk, found by (document number, structure path); the quote picks among versions."""
    out = []
    async with get_session_factory()() as session:
        for c in citations:
            rows = await session.execute(
                select(LegalChunk.content)
                .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                .where(
                    LegalDocument.document_number == c["document_number"],
                    LegalChunk.structure_path == c["structure_path"],
                )
            )
            texts = [r.content for r in rows]
            quote = normalize(c.get("quote") or "")
            best = next(
                (t for t in texts if quote and quote in normalize(t)), texts[0] if texts else c.get("quote", "")
            )
            out.append(f"[{c['label']}] {best}")
    return out


async def judge_one(
    gateway: LLMGateway,
    embedder: EmbeddingService,
    outcome: dict,
    question: str,
    *,
    passages: list[str] | None = None,
    preface: str = "",
    claims_system: str = CLAIMS_SYSTEM,
    verify_system: str = VERIFY_SYSTEM,
) -> dict:
    """The defaults are the Bảng 3.7 judge; ragas_judge_dated passes its own passages, preface and prompts."""
    trace = TraceContext(flow="ragas_judge")
    answer = outcome["answer"]
    if passages is None:
        passages = await cited_passages(outcome["citations"])
    claims = (
        await gateway.structured_completion("judge", claims_system, f"CÂU TRẢ LỜI:\n{answer}", Claims, trace)
    ).claims
    verdicts: list[Verdict] = []
    if claims:
        user = (
            preface + "ĐOẠN TRÍCH:\n" + "\n\n".join(passages) + "\n\nNHẬN ĐỊNH:\n" + "\n".join(f"- {c}" for c in claims)
        )
        verdicts = (await gateway.structured_completion("judge", verify_system, user, Verdicts, trace)).verdicts
    gen = await gateway.structured_completion("judge", RELEVANCY_SYSTEM, f"CÂU TRẢ LỜI:\n{answer}", Generated, trace)
    vectors = await embedder.embed_batch([question, *gen.questions[:N_QUESTIONS]])
    sims = [cosine(vectors[0], v) for v in vectors[1:]]
    supported = sum(v.supported for v in verdicts)
    return {
        "model": outcome["model"],
        "question_id": outcome["question_id"],
        "n_claims": len(verdicts),
        "n_supported": supported,
        "faithfulness": supported / len(verdicts) if verdicts else None,
        "unsupported": [v.claim for v in verdicts if not v.supported],
        "noncommittal": gen.noncommittal,
        "generated_questions": gen.questions[:N_QUESTIONS],
        "answer_relevancy": 0.0 if gen.noncommittal or not sims else fmean(sims),
        "cost_usd": round(sum(e.estimated_cost for e in trace.events), 5),
    }


def summarize(judged: list[dict], skipped: dict[str, int]) -> dict[str, dict]:
    report: dict[str, dict] = {}
    for model in sorted({j["model"] for j in judged}):
        mine = [j for j in judged if j["model"] == model]
        faith = [j["faithfulness"] for j in mine if j["faithfulness"] is not None]
        rel = [j["answer_relevancy"] for j in mine]

        def fmt(values: list[float]) -> str:
            mean, low, high = bootstrap_ci(values)
            return f"{mean:.2f} [{low:.2f}–{high:.2f}]"

        report[model] = {
            "n_judged": len(mine),
            "n_skipped_refusal": skipped.get(model, 0),
            "faithfulness": fmt(faith),
            "answers_fully_faithful": f"{sum(f == 1.0 for f in faith)}/{len(faith)}",
            "answer_relevancy": fmt(rel),
            "unsupported_claims": sum(j["n_claims"] - j["n_supported"] for j in mine),
            "claims_total": sum(j["n_claims"] for j in mine),
            "judge_cost_usd": round(sum(j["cost_usd"] for j in mine), 3),
        }
    return report


async def main_async(judge: str, budget: float, score_only: bool, tag: str, split: str, source_tag: str = "") -> None:
    global OUT, SCORES, SOURCE
    if split != "dev":
        SOURCE = RESULTS / f"compare_generators_{split}.json"
        OUT, SCORES = RESULTS / f"ragas_{split}.json", RESULTS / f"ragas_{split}_scores.json"
    if source_tag:
        SOURCE = RESULTS / f"compare_generators_{split}_{source_tag}.json"
        OUT = RESULTS / f"ragas_{split}_{source_tag}.json"
        SCORES = RESULTS / f"ragas_{split}_{source_tag}_scores.json"
    if tag:
        OUT, SCORES = RESULTS / f"ragas_dev_{tag}.json", RESULTS / f"ragas_dev_{tag}_scores.json"
    settings = get_settings()
    gateway = LLMGateway(settings)
    gateway.routes["judge"] = ModelRoute(judge, None, 90)
    embedder = EmbeddingService(settings)
    rows = {r["id"]: r for r in load_rows(split)}
    outcomes = json.loads(SOURCE.read_text(encoding="utf-8"))["outcomes"]
    judged = load_store()
    done = {(j["model"], j["question_id"]) for j in judged}
    skipped: dict[str, int] = {}
    spent = sum(j["cost_usd"] for j in judged)
    for o in outcomes:
        if not o["ok"] or is_refusal(o) or not o["citations"]:
            skipped[o["model"]] = skipped.get(o["model"], 0) + 1
            continue
        if (o["model"], o["question_id"]) in done or score_only:
            continue
        if spent > budget:
            print(f"budget {budget} USD reached, stopping")
            break
        row = rows[o["question_id"]]
        try:
            result = await judge_one(gateway, embedder, o, row["query"])
        except Exception as exc:  # keep judging the remaining answers
            print(f"{o['model']} {o['question_id']}: judge failed {exc!r}"[:200])
            continue
        spent += result["cost_usd"]
        judged.append(result)
        save(judged, judge)
        print(
            f"{o['model'].split('/')[1]:18} {o['question_id']} "
            f"faith={result['faithfulness']} rel={result['answer_relevancy']:.2f}"
        )
    report = summarize(judged, skipped)
    SCORES.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judge", default="anthropic/claude-sonnet-4.5")
    parser.add_argument("--budget", type=float, default=1.5)
    parser.add_argument("--score-only", action="store_true")
    parser.add_argument("--source-tag", default="", help="judge the answers saved under this --tag")
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    parser.add_argument("--tag", default="", help="suffix for the result files, e.g. pro")
    args = parser.parse_args()
    asyncio.run(main_async(args.judge, args.budget, args.score_only, args.tag, args.split, args.source_tag))


if __name__ == "__main__":
    main()
