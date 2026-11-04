"""Offline input/implementation lock. Never calls providers or the database."""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.modules.tax_qa.domain.clarification import QUESTIONS
from tests.eval.manifest import replay_manifest

SERVICE = Path(__file__).resolve().parents[2]
PLAN = {
    "single_clause": 6,
    "temporal_validity": 8,
    "multi_hop": 6,
    "ambiguous": 4,
    "insufficient_evidence": 4,
    "out_of_scope": 4,
}


def normalized_query(value: str) -> str:
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", value).casefold()))


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_rows(rows: list[dict], previous: list[dict], minimum: int = 32) -> None:
    if len(rows) < minimum:
        raise ValueError(f"Need at least {minimum} independently reviewed rows")
    previous_ids = {r["id"] for r in previous}
    queries = {normalized_query(r["query"]) for r in previous}
    ids: set[str] = set()
    for row in rows:
        identity, query = row.get("id"), normalized_query(row.get("query", ""))
        if not identity or identity in ids or identity in previous_ids or not query or query in queries:
            raise ValueError("Duplicate/previous question or empty ID/query")
        ids.add(identity)
        queries.add(query)
        if row.get("review_status") != "approved" or not row.get("reviewer", "").strip():
            raise ValueError(f"{identity}: independent review missing")
        if row.get("independence_reviewed") is not True or row.get("evidence_reviewed") is not True:
            raise ValueError(f"{identity}: semantic independence/evidence review missing")
        date.fromisoformat(row["as_of_date"])
        date.fromisoformat(row["reviewed_at"])
        if any(type(row.get(k)) is not bool for k in ("must_refuse", "needs_clarification")):
            raise ValueError(f"{identity}: refusal/clarification flags must be booleans")
        for name in ("family_id", "category", "reference_answer"):
            if not row.get(name):
                raise ValueError(f"{identity}: missing {name}")
        if row.get("needs_clarification") and row.get("expected_missing_field") not in QUESTIONS:
            raise ValueError(f"{identity}: missing clarification rubric")
        if not isinstance(row.get("source_chunk_ids"), list) or not isinstance(row.get("secondary_docs"), list):
            raise ValueError(f"{identity}: source_chunk_ids/secondary_docs must be lists")
        if not row.get("must_refuse") and not row.get("needs_clarification"):
            if not all(row.get(k) for k in ("expected_doc", "expected_path", "source_excerpt", "source_chunk_ids")):
                raise ValueError(f"{identity}: incomplete source evidence")
    if minimum == 32:
        if Counter(r["category"] for r in rows) != Counter(PLAN):
            raise ValueError("Holdout v2 requires the fixed 32-question category plan")
        temporal = [r for r in rows if r["category"] == "temporal_validity"]
        families = Counter(r["family_id"] for r in temporal)
        if len(families) != 4 or any(n != 2 for n in families.values()):
            raise ValueError("Temporal questions require four two-question families")
        for family in families:
            if len({r["as_of_date"] for r in temporal if r["family_id"] == family}) != 2:
                raise ValueError("Each temporal pair requires distinct application dates")
        for row in rows:
            expected_refusal = row["category"] in {"out_of_scope", "insufficient_evidence"}
            if row["must_refuse"] != expected_refusal or row["needs_clarification"] != (row["category"] == "ambiguous"):
                raise ValueError("Expected response type disagrees with category")


def build_lock(dataset: Path, previous_path: Path, settings=None) -> dict:
    rows, previous = read_rows(dataset), read_rows(previous_path)
    validate_rows(rows, previous)
    paths = [
        *sorted((SERVICE / "app").rglob("*.py")),
        *sorted((SERVICE / "app/prompts").glob("*.md")),
        *sorted((SERVICE / "tests/eval").glob("*.py")),
    ]

    def sha(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    body = {
        "schema_version": 2,
        "purpose": "holdout_v2_input_lock",
        "rows": len(rows),
        "dataset_sha256": sha(dataset.read_bytes()),
        "previous_dataset_sha256": sha(previous_path.read_bytes()),
        "source_sha256": {p.relative_to(SERVICE).as_posix(): sha(p.read_bytes()) for p in paths},
        "reviewers": sorted({r["reviewer"] for r in rows}),
        "protocol_sha256": sha((SERVICE / "tests/fixtures/holdout_protocol.txt").read_bytes()),
        "settings": replay_manifest([], [], "holdout_v2", None, settings or get_settings())["settings"],
        "limitations": "Review attestations are supplied by the curator; identity/legal correctness are not verified.",
    }
    return {**body, "sha256": sha(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8"))}


def verify_lock(dataset: Path, previous_path: Path, lock_path: Path, settings=None) -> dict:
    stored = json.loads(lock_path.read_text(encoding="utf-8"))
    current = build_lock(dataset, previous_path, settings)
    if stored != current:
        raise ValueError("Holdout lock differs from current data/source/protocol/settings; no model call allowed")
    return stored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--previous", type=Path, default=SERVICE / "tests/eval/golden_qa.jsonl")
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--mode", choices=["baseline", "jev"], default="baseline")
    args = parser.parse_args()
    if args.lock.exists():
        raise ValueError("Lock exists; refusing to overwrite")
    settings = get_settings().model_copy(update={"enable_jev": args.mode == "jev"})
    lock = build_lock(args.dataset, args.previous, settings)
    with args.lock.open("x", encoding="utf-8") as stream:
        json.dump(lock, stream, ensure_ascii=False, indent=2)
    print(f"Locked {lock['rows']} rows: {lock['sha256']}")


if __name__ == "__main__":
    main()
