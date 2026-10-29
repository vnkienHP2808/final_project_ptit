"""Prepare an ungraded, source-bound manual review of a saved reply; never call a model.

python -m tests.eval.request_profile_review --input saved.json --request-types rate --out review.json
Do not use the resulting checklist as a score or an entailment verdict.
"""

import argparse
import hashlib
import json
from pathlib import Path

from app.modules.tax_qa.domain.request_profiles import (
    PROFILE_VERSION,
    PROFILES,
    normalize_request_types,
    review_criteria,
)


def prepare_review(path: Path, types: list[str] | None = None) -> dict:
    payload = path.read_bytes()
    record = json.loads(payload)
    selection_source = "reviewer" if types is not None else "unavailable"
    if types is None:
        for event in record.get("traces", []):
            if event.get("node", event.get("node_name")) == "request_profile_selection":
                detail = event.get("output_excerpt", event.get("excerpt"))
                if detail:
                    selected = json.loads(detail)
                    types = selected.get("request_types")
                    selection_source = selected.get("selected_by", "trace")
    if types is not None and any(t not in PROFILES for t in types):
        raise ValueError("Unknown request type")
    request = record.get("request", {})
    response = record.get("response", {})
    return {
        "kind": "manual_request_profile_review",
        "status": "pending_manual_review",
        "profile_version": PROFILE_VERSION,
        "artifact": path.name,
        "artifact_sha256": hashlib.sha256(payload).hexdigest(),
        "request_types": normalize_request_types(types),
        "selection_source": selection_source,
        "question": request.get("question", ""),
        "answer_verbatim": response.get("answer", ""),
        "citations": response.get("citations", []),
        "provider_status": response.get("status"),
        "checks": [{"criterion": item, "verdict": None, "evidence": ""} for item in review_criteria(types)],
        "notes": "No automated quality score. Verify claims against applicable sources separately; "
        "provider status and nonempty fields do not prove answer quality or legal correctness.",
        "external_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--request-types", nargs="+", choices=list(PROFILES))
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    review = prepare_review(args.input, args.request_types)
    # Preserve historical evaluations and human annotations.
    with args.out.open("x", encoding="utf-8") as target:
        json.dump(review, target, ensure_ascii=False, indent=2)
        target.write("\n")
    print(args.out)


if __name__ == "__main__":
    main()
