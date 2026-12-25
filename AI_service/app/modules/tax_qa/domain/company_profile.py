"""The company's tax profile, kept in the ERP (company_info, db/migrations/002_ai_inputs.sql, REPORT_ERD.md 4.1).

One company per deployment: its owner fills the profile once on the Doanh nghiệp page and every account and every
question uses it (spec 2026-11-17-company-profile-design). The law treats the three business types differently: a sole
proprietor's own salary is not a deductible CIT cost (19/VBHN-BTC Điều 10 khoản 8 điểm d) and a household business
pays on revenue, not CIT. The labels are the words the workflow already reads (applicability.CORPORATE/HOUSEHOLD).
"""

BUSINESS_TYPE_LABELS = {
    "COMPANY": "Công ty TNHH, cổ phần",
    "SOLE_PROPRIETOR": "Doanh nghiệp tư nhân",
    "HOUSEHOLD": "Hộ, cá nhân kinh doanh",
}
VAT_METHOD_LABELS = {
    "DEDUCTION": "Phương pháp khấu trừ",
    "DIRECT": "Phương pháp trực tiếp trên doanh thu",
}


def _industry(raw: dict) -> str | None:
    value = (raw.get("industry") or "").strip()
    return value or None


def company_labels(raw: dict) -> dict:
    """ERP codes (as ErpReader.company_context returns them) to the company_context the workflow reads; a field the
    company has not filled (UNKNOWN or empty) is left out, as if the profile said nothing about it."""
    context = {}
    if label := BUSINESS_TYPE_LABELS.get(raw.get("business_type") or ""):
        context["business_type"] = label
    if label := VAT_METHOD_LABELS.get(raw.get("tax_method") or ""):
        context["tax_method"] = label
    if industry := _industry(raw):
        context["industry"] = industry
    return context


def company_view(raw: dict) -> dict:
    """What GET /ai/chat/company shows every role: codes, labels and whether the type and industry are filled."""
    business = raw.get("business_type") if raw.get("business_type") in BUSINESS_TYPE_LABELS else "UNKNOWN"
    vat = raw.get("tax_method") if raw.get("tax_method") in VAT_METHOD_LABELS else "UNKNOWN"
    industry = _industry(raw)
    return {"business_type": business, "business_type_label": BUSINESS_TYPE_LABELS.get(business),
            "vat_method": vat, "vat_method_label": VAT_METHOD_LABELS.get(vat),
            "industry": industry, "configured": business != "UNKNOWN" and industry is not None}
