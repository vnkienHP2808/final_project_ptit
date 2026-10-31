"""Add `split` (dev/test) and provenance fields to `golden_qa.jsonl`.

    uv run python -m tests.eval.annotate_golden [--seed 20261016] [--force-split]

- `split`: stratified by category; a before/after temporal pair always lands in the same split. Decided once
  and then locked: an existing `split` is never reassigned unless `--force-split` is given. Calibrate on `dev`,
  report on `test`.
- `provenance`: `gemini_kept` (draft question kept verbatim), `gemini_rewritten` (draft question rewritten by the
  reviewer) or `hand_written` (written from a real chunk). `reviewer_edited` marks the rows the human reviewer
  commented on and that were then corrected.
"""

import argparse
import json
import random
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
GOLDEN = HERE / "golden_qa.jsonl"
CANDIDATES = HERE / "golden_candidates.jsonl"

# Rows the human reviewer commented on (2026-10-16) and that were corrected afterwards.
REVIEWER_EDITED = {
    "gqa_002",
    "gqa_015",
    "gqa_021",
    "gqa_025",
    "gqa_027",
    "gqa_028",
    "gqa_029",
    "gqa_030",
    "gqa_033",
    "gqa_034",
    "gqa_036",
    "gqa_045",
    "gqa_048",
    "gqa_050",
}


def assign_split(rows: list[dict], seed: int) -> dict[str, str]:
    """Alternate units (a pair counts as one unit) within each category after a seeded shuffle."""
    rng = random.Random(seed)
    units: dict[str, list[list[str]]] = {}
    pairs: dict[str, list[str]] = {}
    for row in rows:
        if row.get("pair_id"):
            pairs.setdefault(row["pair_id"], []).append(row["id"])
        else:
            units.setdefault(row["category"], []).append([row["id"]])
    category_of = {r["id"]: r["category"] for r in rows}
    for ids in pairs.values():
        units.setdefault(category_of[ids[0]], []).append(ids)
    assignment: dict[str, str] = {}
    flip = 0
    for category in sorted(units):
        group = sorted(units[category])
        rng.shuffle(group)
        for index, ids in enumerate(group):
            side = "dev" if (index + flip) % 2 == 0 else "test"
            for item_id in ids:
                assignment[item_id] = side
        flip += len(group) % 2  # odd categories alternate which side gets the extra unit
    return assignment


def provenance(row: dict, drafts: dict[str, dict]) -> str:
    origin = row.get("origin", "")
    if not origin.startswith("golden_candidates."):
        return "hand_written"
    draft = drafts.get(origin.split(".", 1)[1].split()[0])
    return "gemini_kept" if draft and draft["query"] == row["query"] else "gemini_rewritten"


def annotate(rows: list[dict], drafts: dict[str, dict], seed: int, force_split: bool = False) -> list[dict]:
    split = assign_split(rows, seed)
    out = []
    for row in rows:
        row = dict(row)
        if force_split or "split" not in row:
            row["split"] = split[row["id"]]
        row["provenance"] = provenance(row, drafts)
        row["reviewer_edited"] = row["id"] in REVIEWER_EDITED
        out.append(row)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261016)
    parser.add_argument("--force-split", action="store_true")
    args = parser.parse_args()

    rows = [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.strip()]
    drafts = {
        d["id"]: d for d in (json.loads(x) for x in CANDIDATES.read_text(encoding="utf-8").splitlines() if x.strip())
    }
    rows = annotate(rows, drafts, args.seed, args.force_split)
    GOLDEN.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(Counter(r["split"] for r in rows))
    print(Counter((r["category"], r["split"]) for r in rows))
    print(Counter(r["provenance"] for r in rows), "reviewer_edited:", sum(r["reviewer_edited"] for r in rows))


if __name__ == "__main__":
    main()
