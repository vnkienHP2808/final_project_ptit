"""Copy the eval sets to LangSmith datasets (Việc còn dở B1; 0 USD, no model call).

    python -m tests.eval.langsmith_datasets            # dry run: what would be created/updated, nothing sent
    python -m tests.eval.langsmith_datasets --push     # send to the LangSmith project of LANGSMITH_API_KEY
    python -m tests.eval.langsmith_datasets --push --prune   # also delete examples no longer in the files

Datasets:
  smallbiz-golden-qa       tests/eval/golden_qa.jsonl (50 rows; split dev/test kept as the LangSmith split)
  smallbiz-supermarket-qa  tests/eval/supermarket_qa.v1.json (47 rows with their `check`)

Each example's id is derived from its row id, so a second run creates nothing new: it only updates the rows whose
question or reference changed. The held-out sets (holdout v2) are not uploaded.
"""

import argparse
import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

EVAL = Path(__file__).parent
GOLDEN = EVAL / "golden_qa.jsonl"
SUPERMARKET = EVAL / "supermarket_qa.v1.json"
NAMESPACE = uuid.UUID("6f1d3c52-8a0e-4c3f-9a51-2b7e1c4d9f60")  # fixed: changing it would duplicate every example

DESCRIPTIONS = {
    "smallbiz-golden-qa": "Bộ câu hỏi vàng thuế (golden_qa.jsonl): văn bản/điều kỳ vọng, câu phải từ chối/hỏi lại.",
    "smallbiz-supermarket-qa": "Bộ 47 câu siêu thị (supermarket_qa.v1.json), chấm theo `check`.",
}


@dataclass(frozen=True)
class Example:
    id: str
    inputs: dict[str, Any]
    outputs: dict[str, Any]
    metadata: dict[str, Any]
    split: str | None = None


def example_id(dataset: str, row_id: str) -> str:
    return str(uuid.uuid5(NAMESPACE, f"{dataset}:{row_id}"))


def golden_examples(path: Path = GOLDEN) -> list[Example]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [Example(
        id=example_id("smallbiz-golden-qa", row["id"]),
        inputs={"question": row["query"], "as_of_date": row["as_of_date"]},
        outputs={key: row[key] for key in ("expected_doc", "expected_path", "secondary_docs", "secondary_paths",
                                           "must_refuse", "needs_clarification", "reference_answer")},
        metadata={"row_id": row["id"], "category": row["category"], "tax_types": row["tax_types"],
                  "source_chunk_ids": row["source_chunk_ids"], "source": GOLDEN.name},
        split=row.get("split"),
    ) for row in rows]


def supermarket_examples(path: Path = SUPERMARKET) -> list[Example]:
    from tests.eval.run_supermarket import load_dataset

    data = load_dataset(path)
    return [Example(
        id=example_id("smallbiz-supermarket-qa", row["id"]),
        inputs={"question": row["query"], "as_of_date": data["as_of_date"], "company_context": data["company_context"]},
        outputs={"check": row["check"], "groups": row["groups"], **({"source_gap": row["source_gap"]}
                                                                    if "source_gap" in row else {})},
        metadata={"row_id": row["id"], "groups": row["groups"], "source": SUPERMARKET.name},
    ) for row in data["questions"]]


def local_datasets() -> dict[str, list[Example]]:
    return {"smallbiz-golden-qa": golden_examples(), "smallbiz-supermarket-qa": supermarket_examples()}


@dataclass
class Plan:
    create: list[Example] = field(default_factory=list)
    update: list[Example] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)  # example ids on LangSmith that no row produces any more
    same: int = 0


def _split_of(example: Any) -> str | None:
    split = (example.metadata or {}).get("dataset_split")
    return split[0] if isinstance(split, list) and split else split


def plan(local: list[Example], remote: list[Any]) -> Plan:
    """Compare the rows with what LangSmith holds (examples with id, inputs, outputs, metadata)."""
    held = {str(e.id): e for e in remote}
    out = Plan()
    for example in local:
        current = held.pop(example.id, None)
        if current is None:
            out.create.append(example)
        elif (current.inputs, current.outputs or {}) != (example.inputs, example.outputs) or any(
                (current.metadata or {}).get(k) != v for k, v in example.metadata.items()) or (
                example.split and _split_of(current) != example.split):
            out.update.append(example)
        else:
            out.same += 1
    out.extra = sorted(held)
    return out


def sync(client: Any, name: str, local: list[Example], *, push: bool, prune: bool) -> Plan:
    exists = client.has_dataset(dataset_name=name)
    remote = list(client.list_examples(dataset_name=name)) if exists else []
    todo = plan(local, remote)
    if not push:
        return todo
    dataset = (client.read_dataset(dataset_name=name) if exists
               else client.create_dataset(name, description=DESCRIPTIONS.get(name)))
    if todo.create:
        client.create_examples(dataset_id=dataset.id, examples=[
            {"id": e.id, "inputs": e.inputs, "outputs": e.outputs, "metadata": e.metadata,
             **({"split": e.split} if e.split else {})} for e in todo.create])
    if todo.update:
        client.update_examples(dataset_id=dataset.id, updates=[
            {"id": e.id, "inputs": e.inputs, "outputs": e.outputs, "metadata": e.metadata,
             **({"split": e.split} if e.split else {})} for e in todo.update])
    if prune and todo.extra:
        client.delete_examples(todo.extra)
    return todo


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--push", action="store_true", help="send to LangSmith (default: dry run)")
    parser.add_argument("--prune", action="store_true", help="with --push: delete examples no row produces any more")
    args = parser.parse_args()
    from langsmith import Client

    from app.config import get_settings

    settings = get_settings()
    if not settings.langsmith_api_key:
        raise SystemExit("LANGSMITH_API_KEY is not set (root .env)")
    client = Client(api_key=settings.langsmith_api_key, api_url=settings.langsmith_endpoint or None)
    for name, examples in local_datasets().items():
        todo = sync(client, name, examples, push=args.push, prune=args.prune)
        verb = "done" if args.push else "dry run"
        print(f"{name}: {len(examples)} rows; create {len(todo.create)}, update {len(todo.update)}, "
              f"unchanged {todo.same}, extra on LangSmith {len(todo.extra)}"
              f"{' (deleted)' if args.push and args.prune and todo.extra else ''} [{verb}]")


if __name__ == "__main__":
    main()
