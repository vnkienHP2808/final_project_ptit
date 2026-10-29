"""Apply the new factual guard to archived final responses; no model calls."""

import json
from dataclasses import asdict
from pathlib import Path

from app.modules.tax_qa.domain.applicability import application_risks


def main():
    path = Path("docs/verification/CONVERSATION_UNITS_V17_CLOSEOUT10_20261027.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = []
    for turn in data["turns"]:
        answer = turn["response"]
        context = {}
        for citation in answer.get("citations", []):
            context.setdefault(citation["label"], []).append(citation["quote"])
        state = {**turn["request"], "context_chunks": [{"label": label, "content": "\n".join(quotes)}
                                                       for label, quotes in context.items()],
                 "history": [{"role": "user", "content": prior["request"]["question"]}
                             for prior in data["turns"] if prior["index"] < turn["index"]]}
        risks = [r for r in application_risks(state, answer) if r.field == "unit_accounting"]
        if risks:
            cases.append({"turn": turn["index"], "trace_id": answer["trace_id"],
                          "claim_ids": sorted({r.claim_id for r in risks}), "risks": [asdict(r) for r in risks]})
    result = {"source_artifact": path.name, "provider_calls": 0, "cases": cases,
              "method": "Public final responses have no private bindings. Use all quotes per matching label, "
                        "not a full graph replay or a legal accuracy grade."}
    output = Path("docs/verification/UNIT_ACCOUNTING_GUARD_REPLAY_20261027.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"affected_turns": [c["turn"] for c in cases], "artifact": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
