"""Replay saved response shapes offline; never report this as provider accuracy."""

import hashlib
import json
from pathlib import Path

from pydantic import ValidationError

from app.modules.tax_qa.domain.query import request_sources
from app.modules.tax_qa.domain.request_profiles import select_referenced_outputs
from app.modules.tax_qa.workflows.schemas import ReferencedRewriteResult

SERVICE = Path(__file__).resolve().parents[1]


def main():
    source = SERVICE / "docs/verification/REQUEST_ROUTING_V10_LIVE_OTHER_20261026_224050.json"
    saved = json.loads(source.read_text(encoding="utf-8"))
    failures = [row for row in saved["outcomes"] if not row["matches_expected"]]
    outcomes = []
    for row in failures:
        raw = next(e["output_excerpt"] for e in row["traces"] if e["node_name"] == "rewrite_query")
        try:
            ReferencedRewriteResult.model_validate_json(raw)
        except ValidationError as exc:
            errors = [{"loc": list(e["loc"]), "type": e["type"]} for e in exc.errors(include_input=False)]
        else:
            raise AssertionError("Saved incompatible response was silently accepted")
        outcomes.append(
            {
                "id": row["id"],
                "invalid_shape_detected": True,
                "errors": errors,
                "raw_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            }
        )
    cases = json.loads((SERVICE / "tests/eval/request_routing.cases.json").read_text(encoding="utf-8"))["questions"]
    vat = next(c for c in cases if c["id"] == "rr_rate_vat")
    control = select_referenced_outputs([{"kind": "rate_or_threshold", "source_id": 1}], request_sources(vat))
    assert control["requested_outputs"][0]["evidence"] == vat["question"]
    report = {
        "kind": "offline_contract_regression",
        "source": source.name,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "saved_incompatible_shapes_detected": len(outcomes),
        "outcomes": outcomes,
        "constructed_reference_control": control,
        "external_calls": 0,
        "new_model_predictions": 0,
        "quality_score": None,
        "limitation": "Shape rejection and a constructed reference control are not repaired model answers "
        "or measured semantic accuracy.",
    }
    target = SERVICE / "docs/verification/REQUEST_ROUTING_V11_OFFLINE_CONTRACT_20261026.json"
    with target.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(outcomes)} saved incompatible shapes detected; source text resolved verbatim; external calls: 0")
    print(target.relative_to(SERVICE))


if __name__ == "__main__":
    main()
