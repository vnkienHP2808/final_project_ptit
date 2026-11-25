"""Summarize recorded billing and operational statuses, never combine them into accuracy."""

import json
from collections import Counter
from pathlib import Path


def main():
    runs = []
    for path in sorted(Path("docs/verification").glob("CONVERSATION_UNITS_V17_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        turns = data.get("turns", [])
        if not isinstance(turns, list):
            continue
        runs.append({"artifact": path.name, "complete": data.get("complete"),
                     "kind": "seeded_replay" if data.get("seed_history") else "fresh_session",
                     "turns": len(turns), "statuses": dict(Counter(t.get("response", {}).get("status") for t in turns)),
                     "prompts": data.get("runtime_prompts"),
                     "recorded_cost_usd": data.get("trace_cost_recorded_usd", 0),
                     "latency_s": [t.get("latency_s") for t in turns],
                     "fallback_calls": sum(bool(n.get("used_fallback")) for t in turns for n in t.get("traces", [])),
                     "supplemental_unit_searches": sum(n["node"] == "unit_retrieval"
                        and json.loads(n["output_excerpt"]).get("repair", False)
                        for t in turns for n in t.get("traces", []))})
    summary = {"runs": runs, "total_recorded_cost_usd": round(sum(r["recorded_cost_usd"] for r in runs), 9),
               "accuracy_computed": False,
               "note": "Includes failed and intermediate revisions. These statuses are not accuracy, "
                       "and seeded history is not newly billed model work. Interrupted calls may have unreported cost."}
    target = Path("docs/verification/REQUEST_UNIT_RUNS_SUMMARY_20261027.json")
    target.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"}, ensure_ascii=False))
    print(f"{len(runs)} artifacts: {target}")


if __name__ == "__main__":
    main()
