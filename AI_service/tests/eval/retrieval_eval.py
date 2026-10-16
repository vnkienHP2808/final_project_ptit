"""Retrieval-stage evaluation of Luồng 1 on the golden set (no answer model involved).

    uv run --no-sync python -m tests.eval.run_eval --calibrate-threshold
    uv run --no-sync python -m tests.eval.run_eval --run-full-eval

The question pipeline is the production one up to the relevance gate: intent -> query rewrite (small model through the
gateway, cached in `results/retrieval_inputs.json`) -> hybrid search (bge-m3 + full-text, RRF) -> top-5.

Protocol (keeps the report honest):
- the relevance threshold is chosen on the `dev` split only (plus a few extra out-of-scope drafts that are not in
  the golden set, because dev alone has too few negatives);
- every reported metric comes from the `test` split.
"""

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from statistics import fmean
from typing import Any

from sqlalchemy import select

from app.config import Settings, get_settings
from app.db import get_session_factory
from app.graphs.tax_qa.nodes import TaxQADeps, make_nodes
from app.models.ai_tables import LegalChunk, LegalDocument
from app.services.embedding import EmbeddingService
from app.services.llm_gateway import LLMGateway
from app.services.retrieval import RetrievalService
from app.tracing import TraceContext
from tests.eval.retrieval_metrics import (
    bootstrap_ci,
    choose_threshold,
    coverage_at_k,
    hit_at_k,
    reciprocal_rank,
    sweep_thresholds,
)

HERE = Path(__file__).parent
GOLDEN = HERE / "golden_qa.jsonl"
CANDIDATES = HERE / "golden_candidates.jsonl"
RESULTS = HERE / "results"
FIGURES = HERE / "figures"
INPUTS_CACHE = RESULTS / "retrieval_inputs.json"
RUN_FILE = RESULTS / "retrieval_run.json"

K = 5
EXTRA_NEGATIVES = {"gqa_061": "cal_061", "gqa_062": "cal_062", "gqa_066": "cal_066", "gqa_069": "cal_069"}
ANSWERABLE = {"single_clause", "multi_hop", "temporal_validity"}
OUT_OF_SCOPE = {"out_of_scope_easy", "out_of_scope_hard"}


@dataclass
class Question:
    id: str
    category: str
    query: str
    as_of_date: date
    split: str  # dev | test | calibration_extra
    expected_doc: str | None
    gold_chunk_ids: list[str]
    gold_docs: list[str]
    must_refuse: bool
    needs_clarification: bool
    pair_id: str | None = None


@dataclass
class Retrieved:
    chunk_id: str
    document_number: str
    article: str
    structure_path: str
    similarity: float


@dataclass
class Record:
    question: Question
    intent: str
    tax_type: str | None
    rewritten_query: str
    keywords: list[str]
    retrieved: list[Retrieved] = field(default_factory=list)  # top-20 in fused order

    @property
    def gate_score(self) -> float:
        """What the graph's relevance gate sees: the best similarity within the final top-5."""
        return max((r.similarity for r in self.retrieved[:K]), default=0.0)


# --------------------------------------------------------------------------- loading


def load_questions() -> list[Question]:
    questions = []
    for line in GOLDEN.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        docs = [row["expected_doc"], *row["secondary_docs"]] if row["expected_doc"] else []
        questions.append(
            Question(
                id=row["id"],
                category=row["category"],
                query=row["query"],
                as_of_date=date.fromisoformat(row["as_of_date"]),
                split=row["split"],
                expected_doc=row["expected_doc"],
                gold_chunk_ids=list(dict.fromkeys(row["source_chunk_ids"])),
                gold_docs=list(dict.fromkeys(docs)),
                must_refuse=row["must_refuse"],
                needs_clarification=row["needs_clarification"],
                pair_id=row.get("pair_id"),
            )
        )
    for line in CANDIDATES.read_text(encoding="utf-8").splitlines():
        row = json.loads(line) if line.strip() else None
        if row and row["id"] in EXTRA_NEGATIVES:
            questions.append(
                Question(
                    id=EXTRA_NEGATIVES[row["id"]],
                    category=row["category"],
                    query=row["query"],
                    as_of_date=date.fromisoformat(row["as_of_date"]),
                    split="calibration_extra",
                    expected_doc=None,
                    gold_chunk_ids=[],
                    gold_docs=[],
                    must_refuse=True,
                    needs_clarification=False,
                )
            )
    return questions


def is_answerable(q: Question) -> bool:
    return q.category in ANSWERABLE and not q.must_refuse and not q.needs_clarification


# --------------------------------------------------------------------------- running the pipeline


async def prepare_inputs(
    questions: list[Question], settings: Settings, gateway: LLMGateway, trace: TraceContext, refresh: bool
) -> dict[str, dict[str, Any]]:
    """Intent + query rewrite exactly as the graph does them; cached because they cost tokens."""
    cache: dict[str, Any] = {}
    if INPUTS_CACHE.exists() and not refresh:
        cache = json.loads(INPUTS_CACHE.read_text(encoding="utf-8"))
    models = {"intent": settings.model_intent, "rewrite": settings.model_rewrite}
    nodes = make_nodes(TaxQADeps(gateway=gateway, retrieval=None, settings=settings), trace)  # type: ignore[arg-type]
    for q in questions:
        hit = cache.get(q.id)
        if hit and hit["query"] == q.query and hit["models"] == models:
            continue
        state: dict[str, Any] = {"question": q.query, "history": [], "company_context": {}}
        intent = await nodes["classify_intent"](state)
        state.update(intent)
        rewrite = await nodes["rewrite_query"](state)
        cache[q.id] = {"query": q.query, "models": models, **intent, **rewrite}
        print(f"  prepared {q.id}: intent={intent['intent']} tax_type={intent['tax_type']}")
    RESULTS.mkdir(exist_ok=True)
    INPUTS_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache


async def run_retrieval(questions: list[Question], refresh_inputs: bool = False) -> list[Record]:
    settings = get_settings()
    session_factory = get_session_factory()
    gateway = LLMGateway(settings)
    trace = TraceContext(flow="eval_retrieval")
    inputs = await prepare_inputs(questions, settings, gateway, trace, refresh_inputs)
    retrieval = RetrievalService(session_factory, EmbeddingService(settings), None, settings)
    records = []
    for q in questions:
        prepared = inputs[q.id]
        source_type = prepared["source_type"]
        tax_types = [prepared["tax_type"]] if prepared["tax_type"] and source_type == "legal" else None
        chunks = await retrieval.hybrid_search(
            prepared["rewritten_query"],
            prepared["keywords"],
            tax_types=tax_types,
            on_date=q.as_of_date,
            source_type=source_type,
        )
        records.append(
            Record(
                question=q,
                intent=prepared["intent"],
                tax_type=prepared["tax_type"],
                rewritten_query=prepared["rewritten_query"],
                keywords=prepared["keywords"],
                retrieved=[
                    Retrieved(
                        c.chunk_id,
                        c.document_number,
                        c.structure_path.split(" > ")[0],
                        c.structure_path,
                        round(c.similarity, 4),
                    )
                    for c in chunks
                ],
            )
        )
    tokens_in, tokens_out = trace.total_tokens
    meta = {
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": round(sum(e.estimated_cost for e in trace.events), 6),
        "models": {"intent": settings.model_intent, "rewrite": settings.model_rewrite},
        "embedding_model": retrieval.embedder.model_name if retrieval.embedder else None,
        "run_at": date.today().isoformat(),
    }
    RESULTS.mkdir(exist_ok=True)
    RUN_FILE.write_text(
        json.dumps({"meta": meta, "records": [asdict(r) for r in records]}, ensure_ascii=False, indent=1, default=str),
        encoding="utf-8",
    )
    return records


def load_run() -> list[Record]:
    data = json.loads(RUN_FILE.read_text(encoding="utf-8"))
    records = []
    for raw in data["records"]:
        q = raw["question"]
        q["as_of_date"] = date.fromisoformat(q["as_of_date"])
        records.append(
            Record(
                question=Question(**q),
                intent=raw["intent"],
                tax_type=raw["tax_type"],
                rewritten_query=raw["rewritten_query"],
                keywords=raw["keywords"],
                retrieved=[Retrieved(**r) for r in raw["retrieved"]],
            )
        )
    return records


async def gold_articles(chunk_ids: list[str]) -> dict[str, tuple[str, str]]:
    """chunk_id -> (document_number, 'Điều N') for the gold chunks."""
    if not chunk_ids:
        return {}
    async with get_session_factory()() as session:
        rows = await session.execute(
            select(LegalChunk.id, LegalDocument.document_number, LegalChunk.structure_path)
            .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
            .where(LegalChunk.id.in_(chunk_ids))
        )
        return {r.id: (r.document_number, r.structure_path.split(" > ")[0]) for r in rows}


# --------------------------------------------------------------------------- calibration


def calibrate(records: list[Record], min_accept: float = 0.9) -> dict[str, Any]:
    """Pick the relevance threshold on dev (+ extra negatives only); the test split is never touched here."""
    pool = [r for r in records if r.question.split in {"dev", "calibration_extra"}]
    pos = [r.gate_score for r in pool if is_answerable(r.question)]
    neg = [r.gate_score for r in pool if r.question.category in OUT_OF_SCOPE]
    thresholds = [round(0.20 + 0.01 * i, 2) for i in range(0, 71)]
    points = sweep_thresholds(pos, neg, thresholds)
    youden = choose_threshold(points)
    guarded = choose_threshold(points, min_accept=min_accept)
    return {
        "n_answerable_dev": len(pos),
        "n_out_of_scope_dev": len(neg),
        "answerable_scores": sorted(pos),
        "out_of_scope_scores": sorted(neg),
        "points": [asdict(p) | {"youden": p.youden} for p in points],
        "best_youden": asdict(youden) | {"youden": youden.youden},
        "best_with_min_accept": asdict(guarded) | {"youden": guarded.youden, "min_accept": min_accept},
    }


def plot_calibration(result: dict[str, Any], current: float, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pts = result["points"]
    ts = [p["threshold"] for p in pts]
    chosen = result["best_with_min_accept"]["threshold"]
    blue, orange, grey = "#2a6fb0", "#d9701f", "#6b6b6b"
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.5, 1]})
    left.plot(ts, [p["accept_rate"] for p in pts], color=blue, lw=2, label="Câu có đáp án được chấp nhận")
    left.plot(ts, [p["reject_rate"] for p in pts], color=orange, lw=2, label="Câu ngoài phạm vi bị từ chối")
    for value, label, style in ((current, f"cũ {current:.2f}", ":"), (chosen, f"chọn {chosen:.2f}", "-")):
        left.axvline(value, color=grey, ls=style, lw=1.2)
        left.text(value + 0.005, 0.03, label, rotation=90, color=grey, fontsize=8)
    left.set(
        xlabel="Ngưỡng RELEVANCE_THRESHOLD (cosine)",
        ylabel="Tỷ lệ",
        ylim=(-0.02, 1.05),
        title="Hiệu chỉnh trên tập dev",
    )
    left.legend(loc="center left", fontsize=8, frameon=False)
    left.grid(alpha=0.25)
    for ys, scores, color, name in (
        (1, result["answerable_scores"], blue, f"Có đáp án (n={len(result['answerable_scores'])})"),
        (0, result["out_of_scope_scores"], orange, f"Ngoài phạm vi (n={len(result['out_of_scope_scores'])})"),
    ):
        right.scatter(scores, [ys + ((i % 5) - 2) * 0.03 for i in range(len(scores))], color=color, alpha=0.8, s=26)
        right.text(0.99, ys + 0.2, name, transform=right.get_yaxis_transform(), ha="right", fontsize=8, color=color)
    right.axvline(chosen, color=grey, lw=1.2)
    right.set(xlabel="Điểm liên quan tốt nhất trong top-5", yticks=[], ylim=(-0.4, 1.5), title="Phân bố điểm (tập dev)")
    right.grid(alpha=0.25, axis="x")
    fig.tight_layout()
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, dpi=160)
    plt.close(fig)


# --------------------------------------------------------------------------- metrics on a split


def _ci(values: list[float]) -> dict[str, float]:
    mean, low, high = bootstrap_ci(values)
    return {"mean": round(mean, 4), "ci_low": round(low, 4), "ci_high": round(high, 4), "n": len(values)}


def evaluate(records: list[Record], gold: dict[str, tuple[str, str]], threshold: float, split: str = "test") -> dict:
    """Retrieval metrics on one split. Chunk level = exact gold chunk; article level = same document and Điều;
    document level = same document number.
    """
    rs = [r for r in records if r.question.split == split]
    partner = defaultdict(list)
    for r in rs:
        if r.question.pair_id:
            partner[r.question.pair_id].append(r)
    per_question: list[dict] = []
    levels: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in rs:
        q = r.question
        top = r.retrieved[:K]
        wide = r.retrieved
        views = {
            "chunk": ([c.chunk_id for c in wide], q.gold_chunk_ids),
            "article": (
                [f"{c.document_number}|{c.article}" for c in wide],
                [f"{g[0]}|{g[1]}" for cid in q.gold_chunk_ids if (g := gold.get(cid))],
            ),
            "document": ([c.document_number for c in wide], q.gold_docs),
        }
        item: dict[str, Any] = {
            "id": q.id,
            "category": q.category,
            "gate_score": round(r.gate_score, 4),
            "intent": r.intent,
        }
        if is_answerable(q):
            for level, (ranked, goal) in views.items():
                item[f"recall@5_{level}"] = coverage_at_k(ranked, goal, K)
                item[f"hit@5_{level}"] = hit_at_k(ranked, goal, K)
                item[f"rr@5_{level}"] = reciprocal_rank(ranked, goal, K)
                item[f"recall@20_{level}"] = coverage_at_k(ranked, goal, 20)
                for metric in ("recall@5", "hit@5", "rr@5", "recall@20"):
                    levels[metric + "_" + level]["all"].append(item[f"{metric}_{level}"])
                    levels[metric + "_" + level][q.category].append(item[f"{metric}_{level}"])
            if q.category == "multi_hop":
                item["all_sources_found@5_document"] = float(coverage_at_k(views["document"][0], q.gold_docs, K) == 1.0)
            if q.category == "temporal_validity":
                own = {c.document_number for c in top}
                other = [p for p in partner[q.pair_id] if p.question.id != q.id]
                wrong = {p.question.expected_doc for p in other} - set(q.gold_docs)
                item["temporal_correct"] = float(q.expected_doc in own and not (own & wrong))
                item["temporal_wrong_version_in_top5"] = float(bool(own & wrong))
        accepted = r.gate_score >= threshold
        if q.category in OUT_OF_SCOPE:
            item["refused_by_gate"] = float(not accepted)
            item["refused_by_intent_or_gate"] = float(r.intent == "out_of_scope" or not accepted)
        per_question.append(item)

    def collect(name: str, subset: list[dict] | None = None) -> list[float]:
        return [i[name] for i in (subset if subset is not None else per_question) if name in i]

    summary: dict[str, Any] = {"split": split, "threshold": threshold, "n_questions": len(rs)}
    for key, groups in levels.items():
        summary[key] = {g: _ci(v) for g, v in groups.items()}
    summary["multi_hop_all_sources_found@5_document"] = _ci(collect("all_sources_found@5_document"))
    summary["temporal_filter_accuracy"] = _ci(collect("temporal_correct"))
    summary["temporal_wrong_version_in_top5"] = _ci(collect("temporal_wrong_version_in_top5"))
    summary["out_of_scope_refused_by_gate"] = _ci(collect("refused_by_gate"))
    summary["out_of_scope_refused_by_intent_or_gate"] = _ci(collect("refused_by_intent_or_gate"))
    answerable = [i for i in per_question if "recall@5_chunk" in i]
    summary["answerable_accepted_by_gate"] = _ci([float(i["gate_score"] >= threshold) for i in answerable])
    summary["mean_gate_score_answerable"] = round(fmean(i["gate_score"] for i in answerable), 4) if answerable else None
    return {"summary": summary, "per_question": per_question}


def plot_retrieval_metrics(summary: dict[str, Any], path: Path) -> None:
    """H2: Recall@5 at three granularities and MRR@5 (document level) per question type, with 95% bootstrap CI."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    groups = [
        ("single_clause", "Một điều khoản"),
        ("multi_hop", "Nhiều văn bản"),
        ("temporal_validity", "Theo thời điểm"),
        ("all", "Tất cả"),
    ]
    series = [
        ("recall@5_chunk", "Recall@5 (đúng chunk)", "#2a6fb0"),
        ("recall@5_article", "Recall@5 (đúng Điều)", "#7aa6d6"),
        ("recall@5_document", "Recall@5 (đúng văn bản)", "#d9701f"),
        ("rr@5_document", "MRR@5 (văn bản)", "#6b6b6b"),
    ]
    width = 0.2
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    for s_index, (key, label, color) in enumerate(series):
        xs, ys, lows, highs = [], [], [], []
        for g_index, (group, _) in enumerate(groups):
            cell = summary[key][group]
            xs.append(g_index + (s_index - 1.5) * width)
            ys.append(cell["mean"])
            lows.append(cell["mean"] - cell["ci_low"])
            highs.append(cell["ci_high"] - cell["mean"])
        ax.bar(xs, ys, width, color=color, label=label, yerr=[lows, highs], capsize=2, error_kw={"lw": 0.8})
    ax.set_xticks(range(len(groups)), [f"{name}\n(n={summary['recall@5_chunk'][g]['n']})" for g, name in groups])
    ax.set(
        ylim=(0, 1.05),
        ylabel="Giá trị",
        title="Chất lượng truy hồi trên tập test (top-5, khoảng tin cậy 95% bootstrap)",
    )
    ax.legend(fontsize=8, frameon=False, ncol=2, loc="upper right")
    ax.grid(alpha=0.25, axis="y")
    fig.tight_layout()
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, dpi=160)
    plt.close(fig)
