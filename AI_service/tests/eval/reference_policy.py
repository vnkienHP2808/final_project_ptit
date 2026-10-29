"""Date-scoped reference denominators; original gold and legacy scores remain untouched.

Only an explicit stored legal interval can make a reference contextual rather than required at the
question date. Missing references, tax tags, embedding models and retrieval results never shrink gold.
"""

import argparse
import asyncio
import hashlib
import json
from datetime import date
from pathlib import Path

VERSION = "applicable_references_v1"


def scope_for(row: dict, metadata: dict) -> dict:
    day = date.fromisoformat(row["as_of_date"])
    applicable, contextual, articles, represented, applicable_docs = [], [], set(), set(), set()
    unknown = []
    for cid in dict.fromkeys(row["source_chunk_ids"]):
        if cid not in metadata:
            raise ValueError(f"Missing reference chunk: {cid}")
        ref = metadata[cid]
        represented.add(ref["document_number"])
        starts = [date.fromisoformat(d) for d in (ref.get("document_from"), ref.get("chunk_from")) if d]
        ends = [date.fromisoformat(d) for d in (ref.get("document_to"), ref.get("chunk_to")) if d]
        if starts and ends and max(starts) >= min(ends):
            raise ValueError(f"Invalid stored reference interval: {cid}")
        if (starts and day < max(starts)) or (ends and day >= min(ends)):
            contextual.append(cid)
        else:
            applicable.append(cid)
            applicable_docs.add(ref["document_number"])
            articles.add(f"{ref['document_number']}|{ref['structure_path'].split(' > ')[0]}")
            if not starts and not ends:
                unknown.append(cid)
    answerable = not (row["must_refuse"] or row["needs_clarification"])
    if answerable and (not applicable or row["expected_doc"] not in applicable_docs):
        raise ValueError(f"Primary gold has no applicable reference at question date: {row['id']}")
    declared = {d for d in [row.get("expected_doc"), *row.get("secondary_docs", [])] if d}
    # A document with no chunk mapping remains required, rather than disappearing from the denominator.
    required_docs = (declared - represented) | (declared & applicable_docs)
    return {
        "as_of_date": str(day),
        "applicable_chunk_ids": applicable,
        "contextual_chunk_ids": contextual,
        "applicable_articles": sorted(articles),
        "required_documents": sorted(required_docs),
        "unknown_interval_chunk_ids": unknown,
    }


async def prepare_policy(rows: list[dict]) -> dict:
    from sqlalchemy import select, text

    from app.db import get_session_factory
    from app.models.ai_tables import LegalChunk, LegalDocument

    ids = {cid for row in rows for cid in row["source_chunk_ids"]}
    metadata = {}
    async with get_session_factory()() as session:
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        found = (
            await session.execute(
                select(
                    LegalChunk.id,
                    LegalDocument.document_number,
                    LegalChunk.structure_path,
                    LegalDocument.effective_from.label("document_from"),
                    LegalDocument.effective_to.label("document_to"),
                    LegalChunk.effective_from.label("chunk_from"),
                    LegalChunk.effective_to.label("chunk_to"),
                )
                .join(LegalDocument)
                .where(LegalChunk.id.in_(ids))
            )
        ).mappings()
        for item in found:
            metadata[item["id"]] = {k: str(v) if isinstance(v, date) else v for k, v in item.items() if k != "id"}
    body = {
        "version": VERSION,
        "metadata": metadata,
        "questions": {row["id"]: scope_for(row, metadata) for row in rows},
    }
    sha = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {**body, "sha256": sha}


async def rescore(source_path: Path, output: Path):
    from tests.eval.compare_generators import HERE, score_outcomes

    if output.exists() or output.resolve() == source_path.resolve():
        raise ValueError("Rescore output must be new")
    source = json.loads(source_path.read_text(encoding="utf-8"))
    ids = {r["question_id"] for r in source["outcomes"]}
    golden = HERE / "golden_qa.jsonl"
    if hashlib.sha256(golden.read_bytes()).hexdigest() != source["manifest"]["dataset_sha256"]:
        raise ValueError("Saved source uses a different golden dataset")
    rows = [json.loads(line) for line in golden.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r["id"] in ids]
    policy = await prepare_policy(rows)
    outcomes = []
    complete_graph_capture = (
        "end_to_end" in source.get("evaluation_kind", "")
        or source.get("manifest", {}).get("evaluation_kind") == "end_to_end"
    ) and all("retrieval" in r for r in source["outcomes"])
    for row in source["outcomes"]:
        capture = row.get("retrieval", {})
        if "ranked" in capture or complete_graph_capture:
            row = {
                **row,
                "retrieval_recorded": True,
                "retrieval": {**capture, "candidates": capture.get("candidates", capture.get("ranked", []))},
            }
        outcomes.append(row)
    result = {
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "paid_calls": 0,
        "reference_policy": policy,
        "scores": await score_outcomes(outcomes, rows, policy),
    }
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(
        json.dumps(
            {
                "questions": len(rows),
                "contextual_references": sum(len(s["contextual_chunk_ids"]) for s in policy["questions"].values()),
                "paid_calls": 0,
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(rescore(args.source, args.output))


if __name__ == "__main__":
    main()
