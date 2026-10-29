"""Inventory evidence for a supermarket scope review; never calls providers or changes the corpus.

Run from AI_service: python -m scripts.audit_supermarket_corpus --on-date 2026-10-26 --output <json>
Keyword hits indicate potential sources, not legal applicability or answer correctness.
"""

import argparse
import asyncio
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path

from sqlalchemy import func, or_, select, text

from app.infrastructure.persistence.chunk_repository import build_filters
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, TaxRule

ROOT = Path(__file__).resolve().parents[1]
PROBES = {
    "product_vat": ["cây trồng", "chăn nuôi", "tươi sống", "thực phẩm", "nước uống"],
    "promotion_discount_returns": ["khuyến mại", "chiết khấu thương mại", "hàng bán bị trả lại"],
    "vouchers": ["phiếu mua hàng", "voucher", "phiếu quà tặng"],
    "pos_invoices": ["máy tính tiền"],
    "invoice_correction": ["hóa đơn điều chỉnh", "hóa đơn thay thế"],
    "online_collection": ["thu hộ", "thương mại điện tử"],
    "inventory_methods": ["bình quân gia quyền", "thẻ kho", "sổ chi tiết hàng hóa"],
    "cost_support_docs": ["phiếu nhập kho", "phiếu xuất kho", "bảng tính giá"],
    "expiry_destruction": ["hết hạn sử dụng", "hàng tồn kho hư hỏng"],
    "provisions": ["dự phòng giảm giá hàng tồn kho"],
    "payroll": ["tiền ăn giữa ca", "đồng phục", "thử việc", "tiền lương", "tiền công"],
    "foreign_services": ["nhà thầu nước ngoài", "quảng cáo trực tuyến", "phần mềm nước ngoài"],
    "branch_warehouse": ["địa điểm kinh doanh", "kho hàng", "chi nhánh"],
    "customs": ["thuế nhập khẩu", "thủ tục hải quan"],
}


async def inventory(on_date: date) -> dict:
    corpus_dir = ROOT.parent.parent / "Tailieu" / "du_lieu_phap_luat"
    catalog_path = corpus_dir / "catalog.json"
    catalog_bytes = catalog_path.read_bytes()
    catalog = json.loads(catalog_bytes)
    entries = [entry for entry in catalog["entries"] if entry.get("ingest")]
    result = {
        "kind": "read_only_inventory_and_keyword_presence_not_answer_coverage",
        "on_date_for_db_filters": on_date.isoformat(),
        "paid_model_calls": 0,
        "catalog_as_of": catalog.get("as_of"),
        "catalog_sha256": hashlib.sha256(catalog_bytes).hexdigest(),
        "catalog_ingest_groups": dict(Counter(entry.get("group") for entry in entries)),
        "limitations": [
            "Keyword matches do not prove a complete answer or that a rule applies to a company supermarket.",
            "Some matches concern households/cooperatives or other transaction contexts; review source scope.",
            "This inventory does not validate every source against all amendments published by the review date.",
            "An empty AI tax_rules table does not mean legal RAG cannot answer tax questions; "
            "ERP/SKU data is not audited.",
        ],
    }
    try:
        async with get_session_factory()() as db:
            await db.execute(text("SET TRANSACTION READ ONLY"))
            docs = list((await db.scalars(select(LegalDocument))).all())
            result["document_count"] = len(docs)
            result["chunk_count"] = await db.scalar(select(func.count()).select_from(LegalChunk))
            result["source_types"] = dict(Counter(doc.source_type for doc in docs))
            result["document_types"] = dict(Counter(doc.document_type for doc in docs))
            levels = (
                await db.execute(
                    select(LegalChunk.level, LegalChunk.embedding_model, func.count()).group_by(
                        LegalChunk.level, LegalChunk.embedding_model
                    )
                )
            ).all()
            result["levels"] = [{"level": a, "embedding_model": b, "count": c} for a, b, c in levels]
            result["ai_tax_rules_count"] = await db.scalar(select(func.count()).select_from(TaxRule))
            result["documents"] = [
                {
                    "number": d.document_number,
                    "title": d.title,
                    "type": d.document_type,
                    "tax_types": d.tax_types,
                    "effective_from": d.effective_from,
                    "effective_to": d.effective_to,
                    "status": d.status,
                }
                for d in sorted(docs, key=lambda doc: (doc.document_number, doc.title))
            ]
            filters = build_filters(None, on_date, "legal", embedding_model="BAAI/bge-m3")
            result["eligible_clause_chunks"] = await db.scalar(
                select(func.count()).select_from(LegalChunk).join(LegalDocument).where(*filters)
            )
            probes = {}
            for topic, terms in PROBES.items():
                matches = or_(*(LegalChunk.content.ilike("%" + term + "%") for term in terms))
                rows = (
                    await db.execute(
                        select(LegalDocument.document_number, LegalDocument.document_type, func.count())
                        .select_from(LegalChunk)
                        .join(LegalDocument)
                        .where(*filters, matches)
                        .group_by(LegalDocument.document_number, LegalDocument.document_type)
                        .order_by(func.count().desc())
                    )
                ).all()
                probes[topic] = {
                    "terms": terms,
                    "eligible_keyword_hit_chunks": sum(row[2] for row in rows),
                    "sources": [{"document": a, "type": b, "hit_chunks": c} for a, b, c in rows],
                }
            result["topic_probes"] = probes
    finally:
        await get_engine().dispose()
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--on-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(inventory(args.on_date))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(
        json.dumps(
            {
                "artifact": str(args.output),
                "documents": result["document_count"],
                "chunks": result["chunk_count"],
                "eligible": result["eligible_clause_chunks"],
                "paid_model_calls": 0,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
