"""Golden questions as one-turn scenarios for scripts/run_multiturn_chat.py (plan 2026-12-06-ragas-agent-golden).

    python -m tests.eval.golden_agent_scenarios --file tests/eval/golden_v2.jsonl --out DIR
"""

import argparse
import json
from pathlib import Path


def load_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def scenario_for(row: dict) -> dict:
    # Golden questions are general tax questions ("Công ty tôi..."): no industry, so retail context does not bias them.
    # A household asking must not run under a company profile, and the app only reads a few ways of saying it.
    household = "hộ kinh doanh" in row["query"].lower()
    return {
        "name": f"ragas_agent_{row['id']}",
        "description": "Câu golden, luồng tác tử hiện tại, chấm 4 chỉ số RAGAS",
        "company_context": {"business_type": "Hộ, cá nhân kinh doanh" if household else "Doanh nghiệp"},
        "turns": [{"id": row["id"], "question": row["query"], "as_of_date": row["as_of_date"]}],
    }


def write_scenarios(rows: list[dict], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for row in rows:
        path = out_dir / f"{row['id']}.json"
        path.write_text(json.dumps(scenario_for(row), ensure_ascii=False, indent=2), encoding="utf-8")
        paths.append(path)
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=Path(__file__).with_name("golden_v2.jsonl"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(len(write_scenarios(load_rows(args.file), args.out)), "scenarios")
