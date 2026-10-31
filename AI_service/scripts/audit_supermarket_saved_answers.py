"""Audit saved retail answers and existing sources with SELECT only; no model calls.

This captures evidence for manual review, not an automatic legal correctness score.
"""

import argparse
import asyncio
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path

from sqlalchemy import case, func, or_, select, text

from app.infrastructure.persistence.chunk_repository import build_filters, validity_filters
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation
from app.modules.tax_qa.domain.citations import quote_in_source, text_labels

ROOT = Path(__file__).resolve().parents[1]
FACETS = {
    "inventory_records": (
        ["phiếu nhập kho", "phiếu xuất kho", "thẻ kho", "sổ chi tiết vật tư"],
        ["99/2025/TT-BTC", "133/2016/TT-BTC"],
    ),
    "voucher": (["phiếu mua hàng", "phiếu sử dụng dịch vụ", "voucher"], []),
    "promotion_vat": (["hàng mẫu", "khuyến mại"], ["114/VBHN-VPQH", "18/VBHN-BTC", "69/2025/TT-BTC"]),
    "invoice_incident": (["sự cố", "mất kết nối", "ngừng hoạt động"], ["254/2026/NĐ-CP", "91/2026/TT-BTC"]),
    "invoice_errors": (["sai sót", "sai mã số thuế", "điều chỉnh"], ["254/2026/NĐ-CP", "91/2026/TT-BTC"]),
    "vat_inventory_loss": (["tổn thất", "hết hạn sử dụng"], ["114/VBHN-VPQH", "18/VBHN-BTC"]),
    "cit_inventory_loss": (["tổn thất", "chi phí hủy", "hết hạn sử dụng"], ["19/VBHN-BTC", "20/2026/TT-BTC"]),
    "provisions": (["dự phòng giảm giá hàng tồn kho"], []),
    "cash_payment": (["05 triệu", "20 triệu"], ["19/VBHN-BTC", "20/2026/TT-BTC", "18/VBHN-BTC", "6022/CT-CS"]),
    "individual_suppliers": (
        ["bảng kê thu mua", "người sản xuất", "cá nhân không kinh doanh"],
        ["19/VBHN-BTC", "20/2026/TT-BTC", "6022/CT-CS"],
    ),
    "foreign_suppliers": (["nhà cung cấp nước ngoài", "nhà thầu nước ngoài"], []),
    "pit_contracts": (["03 tháng", "cá nhân cư trú", "cam kết"], ["253/2026/NĐ-CP", "87/2026/TT-BTC"]),
    "pit_benefits": (["đồng phục", "điện thoại", "ăn giữa ca"], ["253/2026/NĐ-CP", "87/2026/TT-BTC"]),
    "branch_warehouse": (["địa điểm kinh doanh", "kho hàng", "chi nhánh"], []),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metadata(chunk, doc):
    return {
        "chunk_id": chunk.id,
        "document_number": doc.document_number,
        "document_title": doc.title,
        "document_type": doc.document_type,
        "issued_date": doc.issued_date,
        "document_status": doc.status,
        "document_effective_from": doc.effective_from,
        "document_effective_to": doc.effective_to,
        "path": chunk.structure_path,
        "level": chunk.level,
        "chunk_status": chunk.status,
        "chunk_effective_from": chunk.effective_from,
        "chunk_effective_to": chunk.effective_to,
        "embedding_model": chunk.embedding_model,
        "token_count": chunk.token_count,
    }


async def audit(args):
    saved = json.loads(args.source.read_text(encoding="utf-8"))
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    if saved["dataset_sha256"] != digest(args.dataset):
        raise ValueError("Dataset differs from the source run; do not silently replace its rubric")
    questions = {q["id"]: q for q in dataset["questions"]}
    ids = [r["id"] for r in saved["results"]]
    if len(ids) != 50 or len(set(ids)) != 50 or set(ids) != set(questions):
        raise ValueError("Expected all 50 distinct saved retail cases")
    day = date.fromisoformat(saved["as_of_date"])
    cited = {c["chunk_id"] for r in saved["results"] for c in r["response"].get("citations", [])}
    report = {
        "kind": "read_only_saved_answer_source_audit_not_automatic_grading",
        "audit_script_sha256": digest(Path(__file__)),
        "paid_model_calls": 0,
        "source_file": str(args.source),
        "source_sha256": digest(args.source),
        "dataset_sha256": digest(args.dataset),
        "on_date": day,
        "source_run_prompts": saved["runtime_prompts"],
        "cases": [],
        "sources": {},
        "limitations": [
            "Quote matching and metadata eligibility do not prove entailment or legal applicability.",
            "Keyword probes are candidate evidence, not answer coverage; counts can overlap.",
            "The run did not save exact complete generation contexts; do not infer exact chunk-rank misses.",
            "This grades the saved v5 run, not current v7 or all future retail questions.",
        ],
    }
    async with get_session_factory()() as db:
        await db.execute(text("SET TRANSACTION READ ONLY"))
        rows = (
            await db.execute(select(LegalChunk, LegalDocument).join(LegalDocument).where(LegalChunk.id.in_(cited)))
        ).all()
        for chunk, doc in rows:
            report["sources"][chunk.id] = {**metadata(chunk, doc), "content": chunk.content}
        valid_ids = set(
            (
                await db.scalars(
                    select(LegalChunk.id).join(LegalDocument).where(LegalChunk.id.in_(cited), *validity_filters(day))
                )
            ).all()
        )
        for row in saved["results"]:
            response = row["response"]
            labels = {c["label"] for c in response.get("citations", [])}
            checks = []
            for citation in response.get("citations", []):
                source = report["sources"].get(citation["chunk_id"])
                checks.append(
                    {
                        **citation,
                        "source_exists": source is not None,
                        "quote_matches": bool(source and quote_in_source(citation["quote"], source["content"])),
                        "metadata_valid_on_date": citation["chunk_id"] in valid_ids,
                    }
                )
            report["cases"].append(
                {
                    "id": row["id"],
                    "question": questions[row["id"]]["query"],
                    "review_criterion": questions[row["id"]]["check"],
                    "response": response,
                    "citation_checks": checks,
                    "answer_labels_without_citation": sorted(text_labels(response["answer"]) - labels),
                    "caveat_labels_without_citation": sorted(
                        set().union(*(text_labels(c) for c in response.get("caveats", []))) - labels
                    ),
                    "recorded_retrieval_context": [
                        t["decision"] for t in row.get("traces", []) if t["node"] == "retrieval_context"
                    ],
                }
            )
        documents = list((await db.scalars(select(LegalDocument))).all())
        report["corpus"] = {
            "documents": len(documents),
            "chunks": await db.scalar(select(func.count()).select_from(LegalChunk)),
            "document_types": dict(Counter(d.document_type for d in documents)),
            "documents_without_effective_from": sum(d.effective_from is None for d in documents),
            "eligible_vector_clauses": await db.scalar(
                select(func.count())
                .select_from(LegalChunk)
                .join(LegalDocument)
                .where(*build_filters(None, day, "legal", "BAAI/bge-m3"))
            ),
            "model_tag_without_vector": await db.scalar(
                select(func.count())
                .select_from(LegalChunk)
                .where(LegalChunk.embedding_model.is_not(None), LegalChunk.embedding.is_(None))
            ),
            "candidate_supplement_presence": {
                number: any(d.document_number == number for d in documents)
                for number in [
                    "48/2019/TT-BTC",
                    "24/2022/TT-BTC",
                    "16/VBHN-BTC",
                    "168/2025/NĐ-CP",
                    "296/2026/NĐ-CP",
                    "107/2016/QH13",
                    "134/2016/NĐ-CP",
                ]
            },
            "amendment_relations": await db.scalar(select(func.count()).select_from(LegalDocumentRelation)),
            "levels": [
                list(r)
                for r in (
                    await db.execute(
                        select(LegalChunk.level, LegalChunk.embedding_model, func.count()).group_by(
                            LegalChunk.level, LegalChunk.embedding_model
                        )
                    )
                ).all()
            ],
            "provision_specialist_documents": [
                {"number": d.document_number, "title": d.title} for d in documents if "dự phòng" in d.title.casefold()
            ],
            "business_registration_documents": [
                {"number": d.document_number, "title": d.title}
                for d in documents
                if "đăng ký doanh nghiệp" in d.title.casefold() or d.title.casefold().startswith("luật doanh nghiệp")
            ],
            "customs_specialist_documents": [
                {"number": d.document_number, "title": d.title}
                for d in documents
                if "hải quan" in d.title.casefold()
                or "thuế xuất khẩu" in d.title.casefold()
                or "thuế nhập khẩu" in d.title.casefold()
            ],
        }
        report["facets"] = {}
        for name, (terms, numbers) in FACETS.items():
            criteria = [or_(*(LegalChunk.content.ilike("%" + term + "%") for term in terms))]
            if numbers:
                criteria.append(LegalDocument.document_number.in_(numbers))
            grouped = (
                await db.execute(
                    select(LegalDocument.document_number, LegalChunk.level, func.count())
                    .join(LegalDocument)
                    .where(*criteria, *validity_filters(day))
                    .group_by(LegalDocument.document_number, LegalChunk.level)
                )
            ).all()
            eligible = (
                await db.execute(
                    select(LegalDocument.document_number, func.count())
                    .select_from(LegalChunk)
                    .join(LegalDocument)
                    .where(*criteria, *build_filters(None, day, "legal", "BAAI/bge-m3"))
                    .group_by(LegalDocument.document_number)
                )
            ).all()
            examples = (
                await db.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(*criteria, *validity_filters(day))
                    .order_by(
                        case((LegalChunk.level == "khoan", 0), else_=1),
                        LegalDocument.document_number,
                        LegalChunk.order_no,
                    )
                    .limit(8)
                )
            ).all()
            forms = (
                await db.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(*criteria, *validity_filters(day), LegalChunk.level == "bieu_mau")
                    .order_by(LegalDocument.document_number, LegalChunk.order_no)
                    .limit(3)
                )
            ).all()
            report["facets"][name] = {
                "terms": terms,
                "restricted_documents": numbers,
                "valid_by_document_level": [list(r) for r in grouped],
                "eligible_vector_clauses": [list(r) for r in eligible],
                "candidate_examples": [{**metadata(c, d), "content": c.content} for c, d in examples],
                "form_examples": [{**metadata(c, d), "content": c.content} for c, d in forms],
            }
    report["integrity_summary"] = {
        "cases": len(report["cases"]),
        "cited_unique_chunks": len(cited),
        "sources_found": len(report["sources"]),
        "citations": sum(len(c["citation_checks"]) for c in report["cases"]),
        "bad_quotes": sum(not x["quote_matches"] for c in report["cases"] for x in c["citation_checks"]),
        "metadata_invalid_citations": sum(
            not x["metadata_valid_on_date"] for c in report["cases"] for x in c["citation_checks"]
        ),
        "caveat_label_cases": [c["id"] for c in report["cases"] if c["caveat_labels_without_citation"]],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, default=str)
    print(json.dumps(report["integrity_summary"], ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "tests/eval/results/supermarket_live_50_v5_20261026.json")
    parser.add_argument("--dataset", type=Path, default=ROOT / "tests/eval/supermarket_qa.v1.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    async def run():
        try:
            await audit(args)
        finally:
            await get_engine().dispose()

    asyncio.run(run())


if __name__ == "__main__":
    main()
