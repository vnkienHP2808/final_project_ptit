"""Replay saved evidence without providers. Truncated traces are explicitly partial."""

import asyncio
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import select

from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk
from app.modules.tax_qa.domain import applicability
from app.modules.tax_qa.domain.citations import quote_in_source, text_labels
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult, render_statement_answer


def complete_prefix_items(excerpt):
    """Decode only complete JSON items before the trace's 500-character boundary."""
    if not excerpt or '"statements"' not in excerpt:
        return []
    rest = excerpt.split('"statements"', 1)[1].lstrip()
    if not rest.startswith(":") or not rest[1:].lstrip().startswith("["):
        return []
    rest = rest[1:].lstrip()[1:].lstrip()
    items = []
    while rest.startswith("{"):
        try:
            item, end = json.JSONDecoder().raw_decode(rest)
        except json.JSONDecodeError:
            break
        items.append(item)
        rest = rest[end:].lstrip().removeprefix(",").lstrip()
    return items


async def main():
    legacy_path = Path("docs/verification/applicability_before_binding_fix_20261027.py")
    legacy_source = legacy_path.read_text(encoding="utf-8")
    namespace = vars(applicability).copy()
    namespace["text_labels"] = text_labels
    exec(compile(legacy_source[legacy_source.index("def application_risks("):], str(legacy_path), "exec"), namespace)
    old_guard = namespace["application_risks"]
    artifacts = [p for p in sorted(Path("docs/verification").glob("CONVERSATION_*.json"))
                 if isinstance((record := json.loads(p.read_text(encoding="utf-8"))).get("turns"), list)
                 and record.get("runtime_prompts", {}).get("rewrite") != "v17"]
    cases, skipped = [], []
    async with get_session_factory()() as session:
        for path in artifacts:
            record = json.loads(path.read_text(encoding="utf-8"))
            for turn in record["turns"]:
                traces = turn.get("traces", [])
                metadata = [json.loads(t["output_excerpt"]) for t in traces
                            if t["node"] == "retrieval_context_chunk"]
                by_id = {m["chunk_id"]: m for m in metadata}
                chunks = (await session.scalars(select(LegalChunk).where(LegalChunk.id.in_(by_id)))).all()
                context = [{"label": by_id[c.id]["label"], "content": c.content} for c in chunks
                           if hashlib.sha256(c.content.encode()).hexdigest() == by_id[c.id]["sha256"]]
                state = {**turn.get("request", {}), "context_chunks": context}
                observed = turn.get("response", {}).get("citation_check", {}).get("applicability_guard", [])
                generation = [t for t in traces if t["node"] == "generate_with_citation"]
                for attempt, event in enumerate(generation):
                    prefix = complete_prefix_items(event.get("output_excerpt"))
                    if not prefix:
                        skipped.append({"artifact": path.name, "turn": turn.get("id"), "attempt": attempt,
                                        "reason": "no_complete_statement_in_excerpt"})
                        continue
                    labels = {r["label"] for s in prefix for r in s["evidence"]}
                    if not labels <= {c["label"] for c in context}:
                        skipped.append({"artifact": path.name, "turn": turn.get("id"), "attempt": attempt,
                                        "reason": "missing_or_changed_source_hash"})
                        continue
                    # Quote indices are resolved only against the hash-matched stored context.
                    answer = render_statement_answer(StatementAnswerResult(statements=prefix, confidence=0), context)
                    additions = []
                    for risk in observed:
                        citation = {"label": risk["label"], "quote": risk["quote"]}
                        if (citation not in answer["citations"] and risk["label"] in labels
                                and any(c["label"] == risk["label"]
                                        and quote_in_source(risk["quote"], c["content"]) for c in context)):
                            answer["citations"].append(citation)
                            additions.append(citation)
                    old, new = old_guard(state, answer), applicability.application_risks(state, answer)
                    cases.append({"artifact": path.name, "turn": turn.get("id"), "attempt": attempt,
                                  "scope": "complete_prefix_statements_only_not_full_draft",
                                  "statements": prefix, "unbound_quotes_from_observed_guard": additions,
                                  "old_risks": [asdict(r) for r in old], "new_risks": [asdict(r) for r in new],
                                  "changed": old != new})
    output = {"provider_calls": 0, "corpus_writes": 0, "artifact_count": len(artifacts),
              "legacy_source_sha256": hashlib.sha256(legacy_source.encode()).hexdigest(),
              "complete_prefix_replays": len(cases), "changed_prefix_replays": sum(c["changed"] for c in cases),
              "limitation": "Trace excerpts end at 500 chars. No full-answer accuracy or full-draft count inferred. "
                            "Observed rejected quotes appended unbound where stated; reconstruction is explicit.",
              "cases": cases, "skipped": skipped}
    target = Path("docs/verification/APPLICABILITY_BINDING_FIX_REPLAY_20261027.json")
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in output.items() if k not in {"cases", "skipped"}}, ensure_ascii=False))
    for case in cases:
        if case["changed"]:
            print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    async def run():
        try:
            await main()
        finally:
            await get_engine().dispose()
    asyncio.run(run())
