"""Two frozen checker controls; --live explicitly enables verify calls only."""

import argparse
import asyncio
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.infrastructure.llm.gateway import LLMGateway
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows.nodes.verification import make_nodes
from app.shared.tracing import TraceContext


async def run(live):
    original = json.loads(Path("docs/verification/CIT_2025_FINAL_LIVE_20261027.json").read_text(encoding="utf-8"))
    old = next(row["response"] for row in original["results"] if row["id"] == "cit25_rate_30bn")
    positive = {"answer": old["citations"][0]["quote"] + " [C1]", "citations": [old["citations"][0]],
                "caveats": [], "confidence": 0.9, "evidence_bindings": {"claims": [[1]], "caveats": []}}
    negative = {**positive, "caveats": [old["caveats"][0]],
                "evidence_bindings": {"claims": [[1]], "caveats": [[1]]}}
    cases = [("supported_rate", positive), ("overbroad_old_caveat", negative)]
    report = {"mode": "live_checker_only" if live else "prepared_offline", "cases": cases,
              "limitation": "Dev regression controls; no new chatbot accuracy estimate", "results": []}
    if not live:
        return report
    settings = get_settings()
    repo = PgVectorChunkRepository(get_session_factory())
    passages = await repo.explanation_passages({("113/VBHN-VPQH", "Điều 10"), ("113/VBHN-VPQH", "Điều 13")},
                                             date(2026, 10, 27))
    contexts = [{**p.to_state(), "label": "C1" if p.structure_path == "Điều 10" else "C2"} for p in passages]
    gateway = LLMGateway(settings)
    for case_id, answer in cases:
        trace = TraceContext()
        deps = TaxQADeps(gateway, None, settings, prompts=PromptVersions(support="v14"))
        state = {"question": "Theo Luật 67/2025/QH15, doanh thu 30 tỷ đồng áp dụng thuế suất bao nhiêu?",
                 "answer": answer, "context_chunks": contexts, "on_date": date(2026, 10, 27),
                 "intent": "tax_question"}
        result = await make_nodes(deps, trace)["verify_support"](state)
        report["results"].append({"id": case_id, "result": result, "trace": [asdict(e) for e in trace.events]})
    await get_engine().dispose()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(run(args.live))
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"mode": result["mode"], "results": len(result["results"])}))


if __name__ == "__main__":
    main()
