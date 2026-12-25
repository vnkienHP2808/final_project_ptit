"""Reject explicit evidence-scope mismatches; this does not decide tax treatment.

Only unambiguous tax names and source sections are used. Mixed-tax clauses still
go through the semantic checker. A reviewed reading link can require a current
normative citation alongside a case-specific letter, without expiring the letter.
"""

import re
from dataclasses import dataclass

from app import tax_codes
from app.modules.tax_qa.domain.citations import normalize, split_claims, text_labels
from app.modules.tax_qa.domain.document_designations import VBHN, mistaken_designations
from app.modules.tax_qa.domain.evidence import item_citations

SECTION = re.compile(
    r"(?:^|[.\n])\s*(?:\d+[.)]\s*)?(?:về\s+)?(?:chính sách\s+)?"
    r"thuế\s+(giá trị gia tăng|gtgt|thu nhập doanh nghiệp|tndn|thu nhập cá nhân|tncn)\s*:",
    re.I,
)


@dataclass(frozen=True)
class EvidenceScopeRisk:
    surface: str
    item_id: int
    label: str
    reason: str


def quote_tax_scope(quote: str, source: str) -> set[str]:
    scope = set(tax_codes.guess_codes(quote)) & set(tax_codes.TAXES)
    if scope:
        return scope
    # In a multi-tax letter, use the heading before this exact quotation. Do not
    # classify the whole letter as every tax mentioned anywhere in its body.
    body, needle = normalize(source), normalize(quote)
    if not needle or body.count(needle) != 1:
        return set()
    offset = body.find(needle)
    heading = None
    for match in SECTION.finditer(source):
        prefix = normalize(source[: match.end()])
        if len(prefix) <= offset:
            heading = match[1]
    return set(tax_codes.guess_codes(heading or "")) & set(tax_codes.TAXES)


def evidence_scope_risks(answer: dict, contexts: list[dict]) -> list[EvidenceScopeRisk]:
    by_label = {c["label"]: c for c in contexts}
    risks = []
    surfaces = [("answer", split_claims(answer.get("answer", ""))), ("caveat", answer.get("caveats", []))]
    for surface, items in surfaces:
        for item_id, claim in enumerate(items, 1):
            citations = item_citations(answer, "claims" if surface == "answer" else "caveats", item_id, claim)
            labels = text_labels(claim)
            claimed_taxes = set(tax_codes.guess_codes(claim)) & set(tax_codes.TAXES)
            cited_documents = {by_label[label].get("document_number") for label in labels if label in by_label}
            for label in sorted(labels & by_label.keys()):
                source = by_label[label]
                number = source.get("document_number") or ""
                if VBHN.fullmatch(number) and mistaken_designations(claim, number):
                    risks.append(EvidenceScopeRisk(surface, item_id, label,
                        f"Sai tên loại văn bản: {number} là Văn bản hợp nhất. "
                        "Giữ đúng số văn bản; không tự gọi là Luật, Nghị định hay Thông tư."))
                required = set(source.get("reference_documents") or [])
                if required and not (required & cited_documents):
                    risks.append(
                        EvidenceScopeRisk(
                            surface,
                            item_id,
                            label,
                            "Công văn tình huống cần được đối chiếu và dẫn quy phạm nền đang áp dụng: "
                            + ", ".join(sorted(required)),
                        )
                    )
                scopes = [quote_tax_scope(c.get("quote", ""), source["content"])
                          for c in citations if c.get("label") == label]
                if claimed_taxes and scopes and all(s and s.isdisjoint(claimed_taxes) for s in scopes):
                    risks.append(
                        EvidenceScopeRisk(
                            surface, item_id, label, "Sắc thuế trong nhận định khác sắc thuế được câu nguồn chứng minh"
                        )
                    )
    return risks
