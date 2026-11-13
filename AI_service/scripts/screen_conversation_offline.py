"""Score the local dialogue screen offline (0 USD): the routing eval set plus every user question in tests/eval.

Uses the real local embedding model, no paid call. Prints a threshold sweep so the thresholds can be chosen on the
routing set and checked on the held-out business questions (plan 2026-11-13-conversation-fast-path, step 2).
The held-out questions are taken as business; the highest-scoring ones are listed so they can be read by hand.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bootstrap import get_embedding_service
from app.config import get_settings
from app.modules.tax_qa.application.conversation_screen import ConversationScreen, load_examples
from app.modules.tax_qa.workflows.conversation import screenable
from scripts.run_conversation_routing import saved_history

ROUTING = Path("tests/eval/conversation_routing.v1.json")


def user_questions(value, found: set[str]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"question", "query"} and isinstance(item, str) and 0 < len(item) <= 600:
                found.add(item.strip())
            else:
                user_questions(item, found)
    elif isinstance(value, list):
        for item in value:
            user_questions(item, found)


def held_out(roots: list[Path]) -> list[str]:
    found: set[str] = set()
    for root in roots:
        for path in sorted(root.rglob("*.json*")):
            if path.resolve() == ROUTING.resolve():
                continue
            text = path.read_text(encoding="utf-8")
            rows = [json.loads(line) for line in text.splitlines() if line.strip()] if path.suffix == ".jsonl" \
                else [json.loads(text)]
            user_questions(rows, found)
    return sorted(found)


async def main(args):
    settings = get_settings()
    screen = ConversationScreen(get_embedding_service(), settings, load_examples())
    routing = json.loads(ROUTING.read_text(encoding="utf-8"))["cases"]
    rows = []
    for case in routing:
        state = {"question": case["question"], "history": saved_history(case.get("history", [])),
                 "conversation_memory": {}}
        rows.append({"id": case["id"], "expected": case["expected"], "question": case["question"],
                     "eligible": screenable(state), **await screen.screen(case["question"])})
    others = [q for q in held_out(args.held_out) if q not in {c["question"] for c in routing}]
    held = [{"question": q, **await screen.screen(q)} for q in others]
    sweep = []
    for similarity in [x / 100 for x in range(70, 96, 1)]:
        for margin in [x / 100 for x in range(0, 21, 2)]:
            def fast(r, s=similarity, m=margin):
                return r["dialogue"] >= s and r["margin"] >= m
            sweep.append({
                "min_similarity": similarity, "min_margin": margin,
                "dialogue_fast": sum(fast(r) and r["eligible"] for r in rows if r["expected"] == "conversation"),
                "dialogue_total": sum(r["expected"] == "conversation" for r in rows),
                "routing_business_leaked": [r["id"] for r in rows if r["expected"] == "business"
                                            and r["eligible"] and fast(r)],
                "held_out_leaked": [r["question"] for r in held if fast(r)],
            })
    result = {"examples": screen.examples["version"], "held_out_sources": [str(p) for p in args.held_out],
              "held_out_count": len(held), "routing": rows,
              "held_out_top": sorted(held, key=lambda r: (-r["dialogue"], -r["margin"]))[:30], "sweep": sweep}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    for r in rows:
        print(f"{r['id']:4} {r['expected']:12} elig={r['eligible']!s:5} d={r['dialogue']:.3f} "
              f"b={r['business']:.3f} m={r['margin']:+.3f}  {r['question'][:60]}")
    print("held-out:", len(held))
    for r in result["held_out_top"][:15]:
        print(f"  d={r['dialogue']:.3f} m={r['margin']:+.3f}  {r['question'][:80]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--held-out", type=Path, nargs="+", default=[Path("tests/eval")])
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(main(parser.parse_args()))
