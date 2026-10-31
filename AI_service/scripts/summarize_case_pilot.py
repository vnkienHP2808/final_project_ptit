"""Summarize all paid attempts and the final two-turn pilot; no provider calls."""

import json
from pathlib import Path


def main():
    root = Path("docs/verification")
    paths = ["CASE_RESOLUTION_PILOT_LIVE_20261028.json", "CASE_RESOLUTION_PILOT_V2_LIVE_20261028.json",
             "CASE_RESOLUTION_ROUTE_LIVE_20261028.json", "CASE_RESOLUTION_PILOT_V3_LIVE_20261028.json"]
    rows = []
    for path in paths:
        data = json.loads((root / path).read_text(encoding="utf-8"))
        rows.append({"artifact": path, "cost_usd": data.get("trace_cost_recorded_usd",
            data.get("recorded_cost_usd", 0)), "kind": data.get("kind", "chat"),
            "statuses": [t["response"]["status"] for t in data.get("turns", [])]})
    run = json.loads((root / paths[-1]).read_text(encoding="utf-8"))
    first, last = run["turns"]
    a, b = first["response"], last["response"]
    checks = {
        "first_asks_product_form": a["status"] == "needs_clarification" and "sơ chế" in a["clarification"],
        "reply_answered_without_reask": b["status"] == "answered" and not b["clarification"],
        "same_product": [p["id"] for p in a["product_resolution"]["products"]] == [2] ==
                        [p["id"] for p in b["product_resolution"]["products"]],
        "import_request_preserved": (b["citation_check"]["request_checks"][0]["request_quote"]
                                     == first["request"]["question"]),
        "case_resolved_by_checker": b["citation_check"]["case_checks"][0]["status"] == "resolved",
        "confirmed_user_quote": any(f["quote"] in last["request"]["question"]
            for c in b["citation_check"]["case_checks"][0]["conditions"] for f in c["facts"]),
        "non_taxable_import_conclusion": "không chịu thuế" in b["answer"] and "nhập khẩu" in b["answer"],
        "no_default_ten_percent": "10%" not in b["answer"],
    }
    assert all(checks.values()), checks
    report = {"scope": "One controlled product context, two actual follow-up model turns; seed is synthetic",
        "passed": True, "checks": checks, "all_attempts": rows,
        "total_recorded_cost_usd": round(sum(row["cost_usd"] for row in rows), 9),
        "pilot_recorded_cost_usd": run["trace_cost_recorded_usd"],
        "latencies_s": [first["latency_s"], last["latency_s"]],
        "server_timing": [first["server_timing"], last["server_timing"]],
        "source": "https://portal.mof.gov.vn/hoidapcstc/home/cthoidap/161788",
        "limits": "Not an overall chatbot accuracy score; old 310s latency cause is still unknown."}
    path = root / "CASE_RESOLUTION_CLOSEOUT_20261028.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps({"passed": True, "total_recorded_cost_usd": report["total_recorded_cost_usd"],
                      "pilot_recorded_cost_usd": report["pilot_recorded_cost_usd"]}))


if __name__ == "__main__":
    main()
