"""Read-only replay of two failed retrieval units; no LLM/JEV calls."""
import argparse
import asyncio
import json
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.infrastructure.llm.embedding import EmbeddingService
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.modules.tax_qa.retrieval import RetrievalService


async def main(after=False):
    settings = get_settings()
    assert settings.embedding_provider == "local"
    service = RetrievalService(PgVectorChunkRepository(get_session_factory()), EmbeddingService(settings),
                               settings=settings)
    records = []
    cases = [
        ("filing", "CONVERSATION_UNITS_V17_ACCOUNTING_FOLLOWUP_20261027.json", 2),
        ("formula", "CONVERSATION_UNITS_V17_CLOSEOUT10_20261027.json", 9),
    ]
    for name, artifact, index in cases:
        data = json.loads((Path("docs/verification") / artifact).read_text(encoding="utf-8"))
        turn = next(t for t in data["turns"] if t["index"] == index)
        units = [json.loads(e["output_excerpt"]) for e in turn["traces"] if e["node"] == "request_unit"]
        for unit in units:
            if name == "filing" and unit["unit_id"] != "U2":
                continue
            for supplement in [[], [unit["fallback_query"]]]:
                keywords = (["cùng tỉnh", "khai thuế giá trị gia tăng", "địa điểm kinh doanh"] if name == "filing"
                            else ["thu nhập tính thuế", "thu nhập chịu thuế", "các khoản lỗ"])
                rows = await service.hybrid_search(unit["query"], keywords if after else [unit["request_quote"]],
                    tax_types=[unit["tax_type"]],
                    on_date=date.fromisoformat(turn["request"].get("as_of_date", "2026-10-27")),
                    additional_queries=supplement, top_k=30)
                record = {"case": name, "unit": unit, "supplement": supplement,
                          "candidates": [{"rank": i, "id": c.chunk_id, "doc": c.document_number,
                                          "path": c.structure_path, "score": c.score}
                                         for i, c in enumerate(rows, 1)]}
                records.append(record)
                print(json.dumps(record, ensure_ascii=False), flush=True)
    stage = "AFTER" if after else "BEFORE"
    Path(f"docs/verification/TARGETED_RETRIEVAL_{stage}_20261027.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    await get_engine().dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--after", action="store_true")
    asyncio.run(main(parser.parse_args().after))
