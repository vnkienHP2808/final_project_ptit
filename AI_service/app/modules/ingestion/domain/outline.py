"""What the reading view needs and the chunks do not keep (spec 2026-11-19-legal-reader §3.1): the preamble and the
Chương/Mục headings, each pinned to the article it opens.

Stored per version (`legal_document_versions.outline`); chunks, embeddings and retrieval do not change.
"""

import re

from app.modules.ingestion.domain.structure import ParsedDocument

# The letterhead (issuer, "Số: …", motto, place and date) and the upper-case type and title above the preamble: the
# reader rebuilds them from the document's metadata. What follows is kept: the legal bases ("Căn cứ …") and, in a
# consolidated text, the list of the laws it consolidates.
LETTERHEAD = re.compile(
    r"^(Số\s*:|Số hiệu\s*:|Độc lập\b|.{0,40},\s*ngày\s+\d+\s+tháng\s+\d+\s+năm\s+\d{4}\.?$)", re.IGNORECASE
)


def _upper(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters)


def _letterhead(line: str) -> bool:
    return _upper(line) or bool(LETTERHEAD.match(line)) or not any(c.isalpha() for c in line)


def _title_tail(line: str) -> bool:
    """A mixed-case title line ("Hướng dẫn Chế độ kế toán doanh nghiệp"): no closing punctuation, not a legal basis."""
    return not line.startswith(("Căn cứ", "Theo đề nghị")) and not line.rstrip().endswith((".", ";", ":"))


def _split(heading: str) -> tuple[str, str]:
    """"Chương I. QUY ĐỊNH CHUNG" -> ("Chương I", "QUY ĐỊNH CHUNG")."""
    label, _, title = heading.partition(". ")
    return label.strip(), title.strip()


def build_outline(parsed: ParsedDocument) -> dict:
    lines = [line.strip() for line in parsed.preamble.splitlines() if line.strip()]
    start = next((i for i, line in enumerate(lines) if not _letterhead(line)), len(lines))
    while start < len(lines) and _title_tail(lines[start]):
        start += 1
    headings: list[dict] = []
    chapter = section = None
    for index, article in enumerate(parsed.articles):
        if article.chapter and article.chapter != chapter:
            label, title = _split(article.chapter)
            headings.append({"kind": "chapter", "label": label, "title": title, "index": index,
                             "before": f"Điều {article.number}"})
            section = None
        if article.section and article.section != section:
            label, title = _split(article.section)
            headings.append({"kind": "section", "label": label, "title": title, "index": index,
                             "before": f"Điều {article.number}"})
        chapter, section = article.chapter, article.section
    return {"preamble": lines[start:], "headings": headings, "articles": len(parsed.articles)}
