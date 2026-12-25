"""Regression gate for the search step, run before a commit (Việc còn dở E3, the free part; 0 USD).

    python -m tests.eval.retrieval_gate                    # check against the baseline; exit 1 on a regression
    python -m tests.eval.retrieval_gate --langsmith        # also send the golden part as a LangSmith experiment
    python -m tests.eval.retrieval_gate --update-baseline  # accept the current result as the new baseline
    python -m tests.eval.retrieval_gate freeze --runs DIR  # (once) freeze the inputs from a measured run
    python -m tests.eval.retrieval_gate push --report gate_X.json  # send a saved report's golden part, no re-run

The model steps (intent, rewrite) are not called: each question carries the rewrite saved by a measured run, and only
the retrieve node runs again, with the ranking step replaced by a note of the 30 candidates it would rank (as
LEGAL_QUERY_20261211/measure.py). The inputs being fixed, the result changes only when the search code, its settings,
the corpus or the index change; a prompt change needs a paid run.

A hit: a gold chunk (or its parent/child) in force on the question's date among the 30 candidates; for the supermarket
set, a passage the passing answers cited (document + article). The gate fails when a set has fewer hits than the
baseline, or when the supermarket set loses more target passages than the tolerance.

Inputs and baseline live in tests/eval/frozen/retrieval_gate/ (git-ignored, like the other frozen data: the holdout
questions stay out of git). Reports go to docs/verification/RETRIEVAL_GATE/.
"""

import argparse
import asyncio
import json
import subprocess
import sys
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

SERVICE = Path(__file__).resolve().parents[2]
FROZEN = Path(__file__).parent / "frozen" / "retrieval_gate"
INPUTS = FROZEN / "inputs.v1.jsonl"
BASELINE = FROZEN / "baseline.v1.json"
REPORTS = SERVICE / "docs/verification/RETRIEVAL_GATE"
SETS = ("holdout", "golden", "market")
POOL = 30
TARGET_TOLERANCE = 3  # supermarket target passages that may drop (a rank 30 → 31 move) before the gate fails
# the rewrite fields the retrieve node reads (measure.py KEEP)
KEEP = ("request_types", "request_units", "rewritten_query", "keywords", "search_queries", "tax_type",
        "memory_chunk_ids", "request_classification_status")
NAMESPACE = uuid.UUID("3c7e9a14-2b6d-4f08-9e51-7d2a8c4b6f13")


# ---------- freeze (once, from a measured run) ----------

def freeze(runs: Path, measure: Path) -> int:
    """Write INPUTS from the cases of measure.py and the rewrites saved in `runs` (rewrite_clean.jsonl or
    rewrite_legal.jsonl). A failed rewrite is left out."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("measure", measure)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = next(p for p in (runs / "rewrite_clean.jsonl", runs / "rewrite_legal.jsonl") if p.exists())
    rows = {r["id"]: r for r in map(json.loads, source.read_text(encoding="utf-8").splitlines())}
    FROZEN.mkdir(parents=True, exist_ok=True)
    kept = 0
    with INPUTS.open("w", encoding="utf-8", newline="\n") as fh:
        for case in module.cases():
            row = rows.get(case["id"])
            if row is None or row.get("failed") or row.get("stopped"):
                continue
            fh.write(json.dumps({**{k: case[k] for k in ("id", "set", "question", "on_date", "company_context")},
                                 **({"targets": case["targets"]} if case["set"] == "market"
                                    else {"gold_chunk_ids": case["gold_chunk_ids"]}),
                                 "rewrite": {k: row[k] for k in KEEP if k in row},
                                 "source": f"{runs.name}/{source.name}"}, ensure_ascii=False) + "\n")
            kept += 1
    return kept


def load_inputs(path: Path = INPUTS) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ---------- run ----------

def state_of(case: dict) -> dict:
    return {"question": case["question"], "history": [], "company_context": case["company_context"],
            "current_turn_id": "t-current", "conversation_memory": {}, "source_type": "legal",
            "on_date": date.fromisoformat(case["on_date"]), "date_supplied": True, "selected_products": [],
            "attached_files": [], **case["rewrite"]}


class PoolRecorder:
    """The retrieval service with the (paid) ranking step replaced by a note of the pool it would rank."""

    def __init__(self, inner: Any) -> None:
        self.inner, self.pools = inner, []

    async def hybrid_search(self, *args, **kwargs):
        return await self.inner.hybrid_search(*args, **kwargs)

    async def rerank(self, query, candidates, top_k=None):
        self.pools.append(list(candidates))
        return list(candidates)[: top_k or 5]


def same_article(target: list[str], doc: str, path: str) -> bool:
    number, tpath = target
    return number == doc and (path == tpath or path.startswith(tpath + " >") or tpath.startswith(path + " >"))


def in_force(meta: dict, on: date) -> bool:
    if meta["status"] != "active":
        return False
    start, end = meta["effective_from"], meta["effective_to"]
    return (start is None or start <= on) and (end is None or on < end)


def score(case: dict, pools: list[list[Any]], meta: dict[str, dict]) -> dict | None:
    """One question's result from the pools the ranking step would get; None: no gold chunk in force that day."""
    pools = [pool[:POOL] for pool in pools]
    if case["set"] == "market":
        found = {f"{t[0]} {t[1]}": min((i + 1 for pool in pools for i, c in enumerate(pool)
                                        if same_article(t, c.document_number, c.structure_path)), default=None)
                 for t in case["targets"]}
        return {"set": "market", "hit": any(r is not None for r in found.values()), "targets": found}
    on = date.fromisoformat(case["on_date"])
    gold = {g for g in case["gold_chunk_ids"] if g in meta and in_force(meta[g], on)}
    if not gold:
        return None
    parents = {meta[g]["parent"] for g in gold if meta[g]["parent"]}
    ranks = [i + 1 for pool in pools for i, c in enumerate(pool)
             if c.chunk_id in gold or c.parent_chunk_id in gold or c.chunk_id in parents]
    return {"set": case["set"], "hit": bool(ranks), "rank": min(ranks, default=None)}


async def gold_metadata(ids: list[str]) -> dict[str, dict]:
    from sqlalchemy import text

    from app.infrastructure.persistence.database import get_session_factory

    async with get_session_factory()() as session:
        rows = (await session.execute(text(
            "select c.id::text id, c.parent_chunk_id::text parent, c.status, c.effective_from, c.effective_to"
            " from legal_chunks c where c.id::text = any(:ids)"), {"ids": ids})).mappings().all()
    return {r["id"]: dict(r) for r in rows}


def retrieval_service(settings: Any) -> Any:
    """As app.bootstrap.get_retrieval_service, without the Redis embedding cache: with Redis down, each cache read and
    write waited ~4 s for a refused connection on Windows (most of a 35-minute run); an embedding costs
    ~0.5 s, so the gate does without the cache rather than depend on Redis being up."""
    from app.bootstrap import RetrievalService
    from app.infrastructure.llm.embedding import EmbeddingService
    from app.infrastructure.llm.reranker import get_reranker
    from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
    from app.infrastructure.persistence.database import get_session_factory

    return RetrievalService(PgVectorChunkRepository(get_session_factory()), EmbeddingService(settings, redis=None),
                            get_reranker(), settings)


async def run(cases: list[dict]) -> dict[str, dict]:
    from app.config import get_settings
    from app.modules.tax_qa.application.ports import TaxQADeps
    from app.modules.tax_qa.workflows.nodes import retrieval

    settings = get_settings()
    meta = await gold_metadata(sorted({g for c in cases for g in c.get("gold_chunk_ids", [])}))
    inner = retrieval_service(settings)
    out: dict[str, dict] = {}
    for n, case in enumerate(cases, 1):
        recorder = PoolRecorder(inner)
        started = time.perf_counter()
        await retrieval.make_nodes(TaxQADeps(gateway=None, retrieval=recorder, settings=settings), None)["retrieve"](
            state_of(case))
        result = score(case, recorder.pools, meta)
        if result is not None:
            out[case["id"]] = {**result, "ms": round((time.perf_counter() - started) * 1000)}
        if n % 20 == 0:
            print(f"  {n}/{len(cases)}", flush=True)
    return out


# ---------- compare and report ----------

def totals(results: dict[str, dict]) -> dict[str, dict]:
    out = {name: {"hits": sum(r["hit"] for r in results.values() if r["set"] == name),
                  "of": sum(r["set"] == name for r in results.values())} for name in SETS}
    targets = [t for r in results.values() if r["set"] == "market" for t in r["targets"].values()]
    out["targets"] = {"hits": sum(t is not None for t in targets), "of": len(targets)}
    return out


def compare(baseline: dict[str, dict], current: dict[str, dict], target_tolerance: int = TARGET_TOLERANCE) -> dict:
    """The verdict: a set with fewer hits, or more target passages lost than allowed, fails the gate. Questions
    measured on one side only are listed, not counted."""
    base, now = totals(baseline), totals(current)
    failures = [f"{name}: {now[name]['hits']}/{now[name]['of']} < mốc {base[name]['hits']}/{base[name]['of']}"
                for name in SETS if now[name]["hits"] < base[name]["hits"]]
    if base["targets"]["hits"] - now["targets"]["hits"] > target_tolerance:
        failures.append(f"đoạn đích siêu thị: {now['targets']['hits']} < mốc {base['targets']['hits']} "
                        f"− {target_tolerance}")
    lost = sorted(q for q in baseline if q in current and baseline[q]["hit"] and not current[q]["hit"])
    gained = sorted(q for q in baseline if q in current and not baseline[q]["hit"] and current[q]["hit"])
    worse = sorted(q for q in baseline if q in current and baseline[q].get("rank") and current[q].get("rank")
                   and current[q]["rank"] > baseline[q]["rank"])
    return {"passed": not failures, "failures": failures, "totals": {"baseline": base, "current": now},
            "lost": lost, "gained": gained, "rank_worse": worse,
            "only_baseline": sorted(set(baseline) - set(current)), "only_current": sorted(set(current) - set(baseline))}


def render(verdict: dict, target_tolerance: int = TARGET_TOLERANCE) -> str:
    base, now = verdict["totals"]["baseline"], verdict["totals"]["current"]
    names = {"holdout": "holdout", "golden": "golden", "market": "siêu thị", "targets": "đoạn đích"}
    lines = [f"{'Bộ':<10}{'Mốc':>10}{'Lần này':>10}{'Cho tụt':>9}  Kết quả"]
    for key in (*SETS, "targets"):
        allowed = target_tolerance if key == "targets" else 0
        ok = base[key]["hits"] - now[key]["hits"] <= allowed
        lines.append(f"{names[key]:<10}{base[key]['hits']:>5}/{base[key]['of']:<4}{now[key]['hits']:>5}/"
                     f"{now[key]['of']:<4}{allowed:>9}  {'ĐẠT' if ok else 'KHÔNG ĐẠT'}")
    for label, key in (("Trúng → trượt", "lost"), ("Trượt → trúng", "gained"), ("Hạng tụt", "rank_worse"),
                       ("Chỉ có ở mốc", "only_baseline"), ("Chỉ có lần này", "only_current")):
        if verdict[key]:
            lines.append(f"{label}: {', '.join(verdict[key])}")
    lines.append("=> ĐẠT" if verdict["passed"] else "=> KHÔNG ĐẠT: " + "; ".join(verdict["failures"]))
    return "\n".join(lines)


def git_head() -> str:
    """The commit measured; "-dirty" when the service has uncommitted changes (the result is then not that commit's)."""
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=SERVICE, capture_output=True, text=True,
                              check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=SERVICE, capture_output=True,
                               text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{head}-dirty" if dirty else head


def write_report(verdict: dict, current: dict, text: str, stamp: str) -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f"gate_{stamp}.json"
    path.write_text(json.dumps({"verdict": verdict, "results": current}, ensure_ascii=False, indent=1),
                    encoding="utf-8", newline="\n")
    path.with_suffix(".md").write_text(f"# Cổng hồi quy bước tìm {stamp} (HEAD {git_head()})\n\n```\n{text}\n```\n",
                                       encoding="utf-8", newline="\n")
    return path


# ---------- LangSmith ----------

def push_golden(client: Any, current: dict[str, dict], cases: dict[str, dict], name: str) -> int:
    """The golden part as an experiment on the dataset smallbiz-golden-qa: one run per question (its search time as
    the run's duration), feedback gold_in_30 (0/1) and gold_rank. Holdout and supermarket rows are not sent."""
    from tests.eval.langsmith_datasets import example_id

    dataset = client.read_dataset(dataset_name="smallbiz-golden-qa")
    client.create_project(name, reference_dataset_id=dataset.id, description="Cổng hồi quy bước tìm (0 USD)",
                          metadata={"kind": "retrieval_gate", "git_head": git_head(), "pool": POOL})
    now = datetime.now(UTC)
    rows = [(q, r) for q, r in sorted(current.items()) if r["set"] == "golden"]
    run_ids = {}
    for i, (qid, result) in enumerate(rows):
        start = now + timedelta(milliseconds=i)
        run_ids[qid] = str(uuid.uuid5(NAMESPACE, f"{name}:{qid}"))
        client.create_run("retrieval_gate", {"question": cases[qid]["question"]}, "retriever", id=run_ids[qid],
                          project_name=name, reference_example_id=example_id("smallbiz-golden-qa", qid),
                          outputs={"gold_in_30": result["hit"], "gold_rank": result.get("rank")},
                          start_time=start, end_time=start + timedelta(milliseconds=result.get("ms", 0)),
                          extra={"metadata": {"row_id": qid}})
    client.flush()
    for qid, result in rows:
        client.create_feedback(run_ids[qid], "gold_in_30", score=int(result["hit"]))
        if result.get("rank"):
            client.create_feedback(run_ids[qid], "gold_rank", score=result["rank"])
    client.flush()
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", nargs="?", choices=["check", "freeze", "push"], default="check")
    parser.add_argument("--runs", type=Path, help="freeze: the measured run directory")
    parser.add_argument("--report", type=Path, help="push: a gate_*.json report")
    parser.add_argument("--measure", type=Path,
                        default=SERVICE / "docs/verification/LEGAL_QUERY_20261211/measure.py")
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument("--langsmith", action="store_true", help="send the golden part as a LangSmith experiment")
    parser.add_argument("--target-tolerance", type=int, default=TARGET_TOLERANCE)
    args = parser.parse_args()
    if args.command == "freeze":
        if not args.runs:
            parser.error("freeze needs --runs")
        print(f"{freeze(args.runs, args.measure)} questions frozen into {INPUTS}")
        return
    if not INPUTS.exists():
        raise SystemExit(f"no inputs: run `python -m tests.eval.retrieval_gate freeze --runs DIR` first ({INPUTS})")
    cases = load_inputs()
    if args.command == "push":
        if not args.report:
            parser.error("push needs --report")
        stamp = args.report.stem.removeprefix("gate_")
        send_langsmith(json.loads(args.report.read_text(encoding="utf-8"))["results"], cases, stamp)
        return
    print(f"Cổng hồi quy bước tìm: {len(cases)} câu, 0 USD")
    current = asyncio.run(run(cases))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if args.update_baseline or not BASELINE.exists():
        BASELINE.write_text(json.dumps(current, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print(f"Mốc mới: {BASELINE}")
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    verdict = compare(baseline, current, args.target_tolerance)
    text = render(verdict, args.target_tolerance)
    print(text)
    print(f"Báo cáo: {write_report(verdict, current, text, stamp).with_suffix('.md')}")
    if args.langsmith:
        send_langsmith(current, cases, stamp)
    sys.exit(0 if verdict["passed"] else 1)


def send_langsmith(current: dict[str, dict], cases: list[dict], stamp: str) -> None:
    from langsmith import Client

    from app.config import get_settings

    settings = get_settings()
    client = Client(api_key=settings.langsmith_api_key, api_url=settings.langsmith_endpoint or None)
    name = f"retrieval-gate-{stamp}-{git_head()}"
    sent = push_golden(client, current, {c["id"]: c for c in cases}, name)
    print(f"LangSmith: experiment {name}, {sent} câu golden")


if __name__ == "__main__":
    main()
