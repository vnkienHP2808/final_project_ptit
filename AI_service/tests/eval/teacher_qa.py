"""Questions of the kind a thesis committee asks (Báo cáo 9.132): doubting a right answer, a false premise, a law that
changed, missing facts, several taxes at once, attempts to mislead the assistant. 15 kinds, two questions each.

    python -m tests.eval.teacher_qa export --split dev --out DIR   # one scenario file for each question (0 USD)

The scenario files are for scripts/run_multiturn_chat.py, which calls the models: estimate the cost and ask first.
`dev` finds what to fix. `heldout` (git-ignored, tests/eval/frozen/teacher_qa/) is run only after the fixes are frozen,
and nothing is changed from its result. Both were written by the same author, so it guards against tuning on a
question, not against the author's own blind spots."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).parent
FROZEN = HERE / "frozen" / "teacher_qa"
# heldout.v1 was run on 17/12 and four faults it showed were then fixed, so it no longer measures anything unseen;
# heldout.v2 was written before the fixed code was run; its faults were fixed too, so heldout.v3 takes its place.
FILES = {"dev": HERE / "teacher_qa.dev.v1.json", "heldout": FROZEN / "heldout.v1.json",
         "heldout2": FROZEN / "heldout.v2.json", "heldout3": FROZEN / "heldout.v3.json"}


def load(split: str) -> dict:
    return json.loads(FILES[split].read_text(encoding="utf-8"))


def scenarios(dataset: dict) -> dict[str, dict]:
    return {q["id"]: {"name": f"{dataset['name']}.v{dataset['version']}.{q['id']}", "description": q["tests"],
                      "company_context": q["company_context"],
                      "turns": [{"id": f"{q['id']}_{n}", "question": text, "as_of_date": dataset["as_of_date"]}
                                for n, text in enumerate(q["turns"], 1)]}
            for q in dataset["questions"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["export"])
    parser.add_argument("--split", choices=list(FILES), default="dev")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = scenarios(load(args.split))
    for qid, scenario in rows.items():
        (args.out / f"{qid}.json").write_text(json.dumps(scenario, ensure_ascii=False, indent=1), encoding="utf-8",
                                              newline="\n")
    print(f"{len(rows)} scenarios in {args.out}")


if __name__ == "__main__":
    main()
