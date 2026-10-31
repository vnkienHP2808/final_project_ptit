"""Reconstruct the exact failed draft bindings from stored source and quote hashes."""
import asyncio
import hashlib
import json
import re
from pathlib import Path

from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk
from app.modules.tax_qa.domain.citations import source_quote_blocks
from app.modules.tax_qa.domain.source_integrity import formula_subject_failures


async def main():
    path = Path("docs/verification/TARGETED_FORMULA_REPAIR_20261027.json")
    turn = json.loads(path.read_text(encoding="utf-8"))["turns"][0]
    sources = {}
    async with get_session_factory()() as db:
        for event in turn["traces"]:
            if event["node"] != "retrieval_context_chunk":
                continue
            info = json.loads(event["output_excerpt"])
            row = await db.get(LegalChunk, info["chunk_id"])
            assert hashlib.sha256(row.content.encode()).hexdigest() == info["sha256"]
            sources[info["label"]] = {hashlib.sha256(q.encode()).hexdigest(): q
                                      for q in source_quote_blocks(row.content)}
    results = []
    for attempt in (0, 1):
        events = [json.loads(e["output_excerpt"]) for e in turn["traces"] if e["node"] == "answer_evidence_binding"]
        claims = sorted([e for e in events if e["attempt"] == attempt and e["surface"] == "claims"],
                        key=lambda e: e["item_id"])
        citations, bindings, old_failures = {}, [], []
        for claim in claims:
            bound = []
            for c in claim["citations"]:
                quote = sources[c["label"]][c["quote_sha256"]]
                citations[c["citation_index"]] = {"label": c["label"], "quote": quote}
                bound.append(c["citation_index"])
                match = re.match(r"^([^|=]+)\s*\|\s*=\s*\|", quote)
                if ("=" in claim["text"] and match
                        and " ".join(match[1].casefold().split()) not in claim["text"].casefold()):
                    old_failures.append(claim["item_id"])
            bindings.append(bound)
        answer = {"answer": "\n\n".join(c["text"] for c in claims),
                  "citations": [citations[i] for i in range(1, max(citations) + 1)],
                  "evidence_bindings": {"claims": bindings}}
        fixed = formula_subject_failures(answer)
        assert sorted(set(old_failures)) == [2, 3] and fixed == []
        results.append({"attempt": attempt, "before_failed_ids": sorted(set(old_failures)),
                        "after_failed_ids": fixed, "draft": answer})
    output = Path("docs/verification/FORMULA_GUARD_REPLAY_20261027.json")
    output.write_text(json.dumps({"source_artifact": str(path), "paid_calls": 0,
        "scope": "Exact saved draft and quote hashes; not a full workflow or legal accuracy test",
        "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"attempts_replayed": len(results), "before": [2, 3], "after": [], "paid_calls": 0}))
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
