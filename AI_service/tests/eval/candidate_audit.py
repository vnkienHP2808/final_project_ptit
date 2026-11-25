"""Offline screening of unapproved candidate rows; never grants review approval."""

import argparse
import json
from collections import Counter
from pathlib import Path

from tests.eval.holdout_gate import PLAN, SERVICE, normalized_query, read_rows


def screen(rows: list[dict], previous: list[dict]) -> dict:
    old_ids = {r["id"] for r in previous}
    old_queries = {normalized_query(r["query"]) for r in previous}
    ids, queries = [r["id"] for r in rows], [normalized_query(r["query"]) for r in rows]
    old_chunks = {c for r in previous for c in r.get("source_chunk_ids", [])}
    overlaps = []
    for row in rows:
        words = set(normalized_query(row["query"]).split())
        nearest = max(
            previous,
            key=lambda r: (
                len(words & set(normalized_query(r["query"]).split()))
                / max(1, len(words | set(normalized_query(r["query"]).split())))
            ),
        )
        other = set(normalized_query(nearest["query"]).split())
        overlaps.append(
            {
                "id": row["id"],
                "nearest_old_id": nearest["id"],
                "word_jaccard": round(len(words & other) / max(1, len(words | other)), 4),
            }
        )
    return {
        "rows": len(rows),
        "categories": dict(Counter(r["category"] for r in rows)),
        "matches_32_question_plan": Counter(r["category"] for r in rows) == Counter(PLAN),
        "duplicate_ids": sorted(k for k, n in Counter(ids).items() if n > 1),
        "duplicate_queries": sorted(k for k, n in Counter(queries).items() if n > 1),
        "old_id_reuse": sorted(set(ids) & old_ids),
        "exact_old_query_reuse": sorted(set(queries) & old_queries),
        "source_chunk_overlap_with_old": sorted({c for r in rows for c in r.get("source_chunk_ids", [])} & old_chunks),
        "approved_rows": sum(r.get("review_status") == "approved" for r in rows),
        "nearest_old_queries": overlaps,
        "limitations": "Lexical screening does not certify semantic independence, legal correctness or eligibility.",
        "model_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--previous", type=Path, default=SERVICE / "tests/eval/golden_qa.jsonl")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = screen(read_rows(args.dataset), read_rows(args.previous))
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "nearest_old_queries"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
