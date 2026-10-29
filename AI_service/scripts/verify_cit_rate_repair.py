"""Replay the saved polarity failure locally; no database, embeddings or model calls.

Run from AI_service: python -m scripts.verify_cit_rate_repair
The output is deterministic regression evidence, not a new chat or model score.
"""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from app.modules.tax_qa.domain.polarity import polarity_risks, revenue_focuses

SERVICE = Path(__file__).resolve().parents[1]


def main():
    source = SERVICE / "docs/verification/CIT_EXPLANATION_V10_LIVE_20261026_193951.json"
    saved = json.loads(source.read_text(encoding="utf-8"))
    answer = {**saved["response"], "answer": saved["response"]["answer"].rstrip(".") + " [C2]."}
    contexts = [
        {"label": label, "content": "\n".join(c["quote"] for c in answer["citations"] if c["label"] == label)}
        for label in ("C1", "C2")
    ]
    risks = polarity_risks(answer, contexts)
    quote = answer["citations"][-1]["quote"]
    correct = {**answer, "answer": quote.rstrip(".") + " [C2]."}
    positive_risks = polarity_risks(correct, contexts)
    if len(risks) != 2 or positive_risks:
        raise AssertionError("Saved failure or positive control did not behave as expected")
    report = {
        "kind": "offline_saved_response_regression",
        "input": source.name,
        "input_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "normalization": "Public response strips inline labels; restore C2 on the final sentence only.",
        "previous_model_checks_passed": saved["response"]["citation_check"],
        "now_blocked": [asdict(r) for r in risks],
        "verbatim_positive_control_blocked": bool(positive_risks),
        "component_checks": revenue_focuses(correct, contexts),
        "external_calls": 0,
        "database_writes": 0,
        "limitation": "No new model output; detects an exact bounded list-scope error, not all semantic errors.",
        "source_sha256": {
            name: hashlib.sha256((SERVICE / name).read_bytes()).hexdigest()
            for name in [
                "app/modules/tax_qa/domain/polarity.py",
                "app/modules/tax_qa/workflows/cit_rate_answer.py",
                "app/modules/tax_qa/workflows/nodes/generation.py",
                "app/modules/tax_qa/workflows/nodes/verification.py",
                "app/modules/tax_qa/application/jev_guard.py",
                "app/prompts/answer_with_citation.v11.md",
            ]
        },
    }
    target = SERVICE / "docs/verification/CIT_RATE_REPAIR_OFFLINE_20261026.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved failure: {len(risks)} component contradictions caught; positive control passes; external calls: 0")
    print(target)


if __name__ == "__main__":
    main()
