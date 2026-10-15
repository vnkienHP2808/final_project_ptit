"""Tax codes shared by tagging (ingestion, catalog), question classification and the retrieval filter.

Two kinds of codes are stored together in `legal_documents.tax_types` / `legal_chunks.tax_types`:
- taxes: what is taxed (VAT, CIT, PIT, SCT = tiêu thụ đặc biệt, FEE = phí và lệ phí);
- topics: rules shared by every tax (invoices, tax administration, penalties, household businesses) plus
  ACCOUNTING, which concerns bookkeeping rather than tax.

A question about one tax retrieves documents of that tax and the cross-cutting topics; a question about a
topic only (e.g. invoices) is not filtered, because invoice rules also sit inside the tax laws.
"""

TAXES = ("VAT", "CIT", "PIT", "SCT", "FEE")
CROSS_CUTTING = ("INVOICE", "TAX_ADMIN", "PENALTY", "HKD", "OTHER")
ALL_CODES = (*TAXES, "INVOICE", "TAX_ADMIN", "PENALTY", "HKD", "ACCOUNTING", "OTHER")

KEYWORDS: dict[str, tuple[str, ...]] = {
    "VAT": ("giá trị gia tăng", "gtgt", "vat"),
    "CIT": ("thu nhập doanh nghiệp", "tndn"),
    "PIT": ("thu nhập cá nhân", "tncn"),
    "SCT": ("tiêu thụ đặc biệt", "ttđb"),
    "FEE": ("lệ phí", "môn bài", "trước bạ"),
    "INVOICE": ("hóa đơn", "hoá đơn", "chứng từ điện tử", "biên lai"),
    "TAX_ADMIN": ("quản lý thuế", "thời hạn nộp thuế", "đăng ký thuế", "mã số thuế"),
    "PENALTY": ("xử phạt", "vi phạm hành chính"),
    "HKD": ("hộ kinh doanh", "cá nhân kinh doanh"),
    "ACCOUNTING": ("kế toán",),
}

DESCRIPTIONS = {
    "VAT": "thuế giá trị gia tăng",
    "CIT": "thuế thu nhập doanh nghiệp",
    "PIT": "thuế thu nhập cá nhân",
    "SCT": "thuế tiêu thụ đặc biệt",
    "FEE": "phí, lệ phí (môn bài, trước bạ)",
    "INVOICE": "hóa đơn, chứng từ",
    "TAX_ADMIN": "quản lý thuế (đăng ký, kê khai, nộp, hoàn thuế nói chung)",
    "PENALTY": "xử phạt vi phạm hành chính",
    "HKD": "hộ kinh doanh, cá nhân kinh doanh",
    "ACCOUNTING": "kế toán",
    "OTHER": "khác",
}


def guess_codes(text: str) -> list[str]:
    """Codes whose keywords occur in the text, or ["OTHER"]."""
    lowered = text.lower()
    found = [code for code, words in KEYWORDS.items() if any(word in lowered for word in words)]
    return found or ["OTHER"]


def normalize(codes: list[str]) -> list[str]:
    """Known codes only, sorted and deduplicated; OTHER is dropped when a more precise code is present."""
    known = {c.strip().upper() for c in codes} & set(ALL_CODES)
    if len(known) > 1:
        known.discard("OTHER")
    return sorted(known)


def question_code(codes: list[str]) -> str:
    """One code for a question: its single tax, else its single topic, else OTHER."""
    taxes = [c for c in codes if c in TAXES]
    if len(taxes) == 1:
        return taxes[0]
    if taxes:
        return "OTHER"
    topics = [c for c in codes if c != "OTHER"]
    return topics[0] if len(topics) == 1 else "OTHER"


def retrieval_codes(question_codes: list[str] | None) -> list[str] | None:
    """Document codes a question may retrieve, or None for no filter."""
    taxes = sorted({c for c in question_codes or [] if c in TAXES})
    if not taxes:
        return None
    return sorted({*taxes, *CROSS_CUTTING})
