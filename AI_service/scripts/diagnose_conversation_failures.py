"""Read-only offline diagnosis. No provider calls or corpus changes."""

import asyncio
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import select

from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument
from app.modules.tax_qa.domain.applicability import application_risks
from app.modules.tax_qa.domain.citations import source_quote_choices


async def main():
    ids = ["24f06081-2f1f-452c-9a84-2b1301203f96", "0170fe78-b61c-41b0-9829-bd303bc016d2",
           "450e3ede-0107-4a46-9fea-23ae308225ab", "919844f0-d3ea-4c4f-a46a-504ddd5c208b"]
    rows = []
    async with get_session_factory()() as session:
        result = await session.execute(select(LegalChunk, LegalDocument).join(
            LegalDocument, LegalChunk.document_id == LegalDocument.id).where(LegalChunk.id.in_(ids)))
        for chunk, doc in result:
            rows.append({"id": chunk.id, "document": doc.document_number, "title": doc.title,
                         "structure_path": chunk.structure_path, "chunk_status": chunk.status,
                         "document_status": doc.status, "tax_types": chunk.tax_types,
                         "effective_from": chunk.effective_from, "effective_to": chunk.effective_to,
                         "document_from": doc.effective_from, "document_to": doc.effective_to,
                         "sha256": hashlib.sha256(chunk.content.encode()).hexdigest(), "content": chunk.content})
    target = next(r for r in rows if r["id"] == ids[0])
    choices = source_quote_choices(target["content"])
    corporate = next(q for q in choices if "Trên hóa đơn phải thể hiện tên" in q)
    household = next(q for q in choices if "Trường hợp hộ kinh doanh, cá nhân kinh doanh" in q)
    state = {"company_context": {"business_type": "doanh nghiệp"}, "question": "Hóa đơn của doanh nghiệp?",
             "context_chunks": [{"label": "C4", "content": target["content"]}]}
    def reproduce(quotes, binding):
        answer = {"answer": "Doanh nghiệp ghi tên, địa chỉ, mã số thuế trên hóa đơn. [C4]",
                  "citations": [{"label": "C4", "quote": q} for q in quotes],
                  "evidence_bindings": {"claims": [[binding]], "caveats": []}}
        return [asdict(r) for r in application_risks(state, answer)]
    diagnosis = {
        "method": "read_only_database_and_offline_minimal_reproduction_not_full_model_replay",
        "provider_calls": 0,
        "guard_reproduction": {
            "corporate_quote": corporate, "household_quote": household,
            "only_bound_corporate_quote": reproduce([corporate], 1),
            "same_bound_quote_with_unbound_household_last": reproduce([corporate, household], 1),
            "same_bound_quote_citation_order_reversed": reproduce([household, corporate], 2),
            "actually_bound_household_but_corporate_last": reproduce([household, corporate], 1),
        },
        "source_metadata": [{k: v for k, v in r.items() if k != "content"} for r in rows],
        "source_q7": choices[6],
    }
    output = Path("docs/verification/APPLICABILITY_BINDING_FIX_REPRO_20261027.json")
    output.write_text(json.dumps(diagnosis, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(diagnosis, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    async def run():
        try:
            await main()
        finally:
            await get_engine().dispose()
    asyncio.run(run())
