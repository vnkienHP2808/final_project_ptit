"""Read stored before/after requests, costs and trace timings; no model calls."""

import json
from pathlib import Path


def main():
    root = Path("docs/verification")
    before = json.loads((root / "CIT_CALCULATION_SINGLE_LIVE_20261028.json").read_text(encoding="utf-8"))
    after = json.loads((root / "CIT_CALCULATION_LATENCY_ROUND1_R2_LIVE_20261028.json").read_text(encoding="utf-8"))
    failed = json.loads((root / "CIT_CALCULATION_LATENCY_ROUND1_LIVE_20261028.json").read_text(encoding="utf-8"))
    b, a = before["turns"][0], after["turns"][0]
    assert b["request"]["question"] == a["request"]["question"]
    assert b["request"]["company_context"] == a["request"]["company_context"]
    assert b["request"]["as_of_date"] == a["request"]["as_of_date"]
    assert before["runtime_models"] == after["runtime_models"]

    def stats(run, turn):
        response, traces = turn["response"], turn["traces"]
        relevant = response.get("citation_check") or {}
        batch = next((t["duration_ms"] for t in traces if t["node"] == "unit_retrieval_batch"), None)
        return {"status": response["status"], "latency_s": turn["latency_s"],
            "server_timing": turn.get("server_timing"),
            "cost_usd": run["trace_cost_recorded_usd"], "needs_expert": response.get("needs_expert"),
            "schema_repair_count": sum(t["node"] == "structured_output_repair" for t in traces),
            "keyword_normalizations": [json.loads(t["output_excerpt"]) for t in traces
                                       if t["node"] == "rewrite_keyword_normalization"],
            "retrieval_wall_ms": batch if batch is not None else sum(t["duration_ms"] for t in traces
                if t["node"] in {"query_embedding", "retrieval_sql", "jev_rerank_chunks"}),
            "embedding_encodes": sum(t["node"] == "embedding_encode" for t in traces),
            "generation_input_tokens": sum(t["input_tokens"] for t in traces if t["node"] == "generate_with_citation"),
            "verify_input_tokens": sum(t["input_tokens"] for t in traces if t["node"] == "verify_citation_support"),
            "quotes_failed": relevant.get("quotes_failed"), "claims_failed": relevant.get("claims_failed"),
            "request_checks": relevant.get("request_checks"), "case_checks": relevant.get("case_checks"),
            "answer": response["answer"],
            "model_phases": [{k: t[k] for k in ("node", "model", "duration_ms", "used_fallback")}
                             for t in traces if t.get("model")
                             and t["node"] not in {"query_embedding", "embedding_encode"}]}
    old, new = stats(before, b), stats(after, a)
    delta = b["latency_s"] - a["latency_s"]
    report = {"kind": "one_controlled_before_after_comparison", "same_question_context_date_and_model_config": True,
        "before": old, "after": new, "observed_seconds_saved": round(delta, 3),
        "observed_latency_reduction_percent": round(delta / b["latency_s"] * 100, 1),
        "first_attempt": stats(failed, failed["turns"][0]),
        "total_round_cost_usd": failed["trace_cost_recorded_usd"] + after["trace_cost_recorded_usd"],
        "limits": "Single sample each, not p50/p95 or a guarantee; cache/provider variance may affect timings."}
    with (root / "LATENCY_ROUND1_COMPARISON_20261028.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps({"before_s": old["latency_s"], "after_s": new["latency_s"], "cost_usd": new["cost_usd"],
        "schema_repairs": new["schema_repair_count"], "seconds_saved": report["observed_seconds_saved"]}))


if __name__ == "__main__":
    main()
