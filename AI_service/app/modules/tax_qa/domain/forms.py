"""Bounded lexical access to stored forms; no embedding or legal checklist inferred."""

import re
from dataclasses import dataclass

from app.modules.tax_qa.domain.citations import normalize
from app.modules.tax_qa.domain.retrieval import RetrievedChunk

ALIASES = ("phiếu nhập kho", "phiếu xuất kho", "thẻ kho", "sổ chi tiết vật tư", "bảng kê thu mua")
FORM_CODE = re.compile(r"\b\d{1,2}[a-z]?(?:\s*[-/]\s*)(?:vt|tndn|tt|dn|dnn)\b", re.I)


@dataclass(frozen=True)
class FormLookup:
    terms: tuple[str, ...]
    documents: tuple[str, ...] = ()


def form_text(text: str) -> str:
    return re.sub(r"\s*([-/])\s*", r"\1", normalize(text))


def form_lookup(query: str, keywords: list[str]) -> FormLookup:
    text = normalize(" ".join([query, *keywords]))
    terms = [term for term in ALIASES if term in text]
    terms.extend(re.sub(r"\s*([-/])\s*", r"\1", m[0]) for m in FORM_CODE.finditer(text))
    records = any(term in text for term in ("hồ sơ", "chứng từ", "mẫu", "sổ", "chứng minh"))
    if records and any(term in text for term in ("giá vốn", "bình quân", "nhập xuất tồn", "hàng tồn kho")):
        terms.extend(ALIASES[:4])
    if "bảng kê" in text and any(term in text for term in ("thu mua", "không có hóa đơn", "không hóa đơn")):
        terms.append("bảng kê thu mua")
    regimes = tuple(
        number
        for shorthand, number in (("133", "133/2016/TT-BTC"), ("99", "99/2025/TT-BTC"))
        if re.search(rf"\b(?:(?:tt|thông tư(?: số)?)\s*{shorthand}|{shorthand}/(?:2016|2025)/tt-btc)\b", text)
    )
    return FormLookup(tuple(dict.fromkeys(terms))[:6], regimes)


def rank_forms(rows: list[RetrievedChunk], lookup: FormLookup, top_k: int) -> list[RetrievedChunk]:
    """Prefer a form's named heading/instructions over incidental mentions in other forms."""
    selected = []
    seen = set()
    for term in lookup.terms:
        matching = [c for c in rows if form_text(term) in form_text(c.content)]
        if not FORM_CODE.fullmatch(term):
            # A reference to a stock card in another form's instructions is not
            # the stock-card form. Require a named heading/catalogue line.
            matching = [c for c in matching if re.search(rf"(?im)^\s*{re.escape(term)}\s*(?:$|[-–(])", c.content)]
        matching.sort(
            key=lambda c: (
                not bool(re.search(rf"(?im)^\s*{re.escape(term)}\s*$", c.content)),
                form_text(c.content).find(form_text(term)),
                c.token_count,
                c.document_number,
                c.structure_path,
            )
        )
        for chunk in matching:
            if chunk.chunk_id not in seen:
                selected.append(chunk)
                seen.add(chunk.chunk_id)
                break
        if len(selected) >= top_k:
            break
    return selected
