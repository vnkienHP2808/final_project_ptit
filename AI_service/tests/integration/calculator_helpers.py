"""Seeds the six CIT rules with their legal documents, versions and chunks directly through the ORM (ai_test), and
the source of the seed file's provisional-payment rule."""

from datetime import date
from decimal import Decimal

from app.infrastructure.persistence.models import (
    CalculatorRule,
    LegalChunk,
    LegalDocument,
    LegalDocumentVersion,
)
from tests.unit.cit_rule_fixtures import FALLBACK

# rule_key -> (document key, structure_path, quote); identical to the seed file of Task 7
SOURCES = {
    "cit.rate.standard": ("113", "Điều 10", "Thuế suất thuế thu nhập doanh nghiệp là 20%"),
    "cit.rate.tier_15": (
        "113", "Điều 10",
        "Thuế suất 15% áp dụng đối với doanh nghiệp có tổng doanh thu năm không quá 03 tỷ đồng"),
    "cit.rate.tier_17": (
        "113", "Điều 10",
        "Thuế suất 17% áp dụng đối với doanh nghiệp có tổng doanh thu năm từ trên 03 tỷ đồng "
        "đến không quá 50 tỷ đồng"),
    "cit.revenue_basis.prior_year": (
        "113", "Điều 10", "là tổng doanh thu của kỳ tính thuế thu nhập doanh nghiệp trước liền kề"),
    "cit.exclusion.related_party": (
        "19", "Điều 11 > Khoản 4",
        "Thuế suất 15% và 17% quy định tại Điều này không áp dụng đối với doanh nghiệp được thành lập "
        "theo quy định của pháp luật Việt Nam là công ty con hoặc công ty có quan hệ liên kết"),
    "cit.formula.taxable_income_times_rate": (
        "113", "Điều 11",
        "Số thuế thu nhập doanh nghiệp phải nộp trong kỳ tính thuế được tính bằng thu nhập tính thuế "
        "nhân với thuế suất"),
    # in the seed file only (plan 2026-11-12-cit-calculator-chat-phase2 step 5b); `with_rules` seeds FALLBACK's six
    "cit.payment.quarterly_provisional": (
        "252", "Điều 24",
        "Người nộp thuế phải tự xác định số thuế, khoản thu khác tạm nộp hằng quý nhưng tổng số thuế, khoản thu "
        "khác đã tạm nộp của 04 quý không được thấp hơn 80% số thuế, khoản thu khác phải nộp theo quyết toán năm "
        "của người nộp thuế tự kê khai"),
}
DOCUMENTS = {"113": "113/VBHN-VPQH", "19": "19/VBHN-BTC", "252": "252/2026/NĐ-CP"}


async def seed_cit_rules(
    session_factory, *, documents: dict | None = None, with_rules: bool = True
) -> dict[str, str]:
    """Returns {rule_key: rule_id, "doc_113": ..., "version_113": ..., "chunk_113_<path>": ..., "doc_19": ...}.

    `documents` maps "113"/"19" to extra LegalDocument column values (for example an effective_to).
    `with_rules=False` creates only documents, versions and chunks (Task 7 seeds the rules itself).
    """
    documents = documents or {}
    ids: dict[str, str] = {}
    async with session_factory() as session:
        for key, number in DOCUMENTS.items():
            document = LegalDocument(
                document_number=number, title=f"Văn bản {number}", document_type="luat", minio_key=f"test/{key}",
                status="active", effective_from=date(2020, 1, 1), **documents.get(key, {}),
            )
            session.add(document)
            await session.flush()
            version = LegalDocumentVersion(
                document_id=document.id, version_no=1, minio_key=f"test/{key}/1", review_status="published")
            session.add(version)
            await session.flush()
            document.active_version_id = version.id
            ids[f"doc_{key}"], ids[f"version_{key}"] = document.id, version.id
            for path in sorted({path for k, path, _ in SOURCES.values() if k == key}):
                content = "\n".join(quote for k, p, quote in SOURCES.values() if k == key and p == path)
                chunk = LegalChunk(document_id=document.id, document_version_id=version.id, structure_path=path,
                                   content=content, token_count=30, level="dieu", status="active")
                session.add(chunk)
                await session.flush()
                ids[f"chunk_{key}_{path}"] = chunk.id
        for spec in FALLBACK if with_rules else ():
            key, path, quote = SOURCES[spec["rule_key"]]
            rule = CalculatorRule(
                rule_key=spec["rule_key"], value=Decimal(spec["value"]) if spec["value"] is not None else None,
                unit=spec["unit"], conditions=spec["conditions"], period_from=2025,
                legal_document_id=ids[f"doc_{key}"], verified_version_id=ids[f"version_{key}"],
                verified_relation_ids=[], structure_path=path, chunk_id=ids[f"chunk_{key}_{path}"],
                source_quote=quote, status="active",
            )
            session.add(rule)
            await session.flush()
            ids[spec["rule_key"]] = rule.id
        await session.commit()
    return ids
