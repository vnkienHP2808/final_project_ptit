"""Normalization of extracted legal text before structure parsing."""

import re
import unicodedata

PAGE_NUMBER = re.compile(r"^\s*(?:-\s*\d+\s*-|Trang\s+\d+(?:\s*/\s*\d+)?)\s*$", re.IGNORECASE)
HEADING = re.compile(r"^(?:Chương|Mục|Điều|Phần)\s+\S+", re.IGNORECASE)
SENTENCE_END = (".", ":", ";", "!", "?")
LIST_ITEM = re.compile(r"^(?:\d+\.|[a-zđ]\))\s")
# Running header of the Official Gazette, printed on every page: "12 CÔNG BÁO/Số 895 + 896/Ngày 15-7-2025"
# (even pages) or "CÔNG BÁO/Số 895 + 896/Ngày 15-7-2025 13" (odd pages; before 2012 "... + 162 ngày 29-3-2011").
# PDF extraction often glues the first line of the page to it.
CONG_BAO = re.compile(r"^(?P<even>\d+\s+)?CÔNG BÁO/Số\s*[\d\s+]+?\s*/?\s*[Nn]gày\s*\d{1,2}-\d{1,2}-\d{4}\s*")
# Separator rules under the issuer and motto ("_______").
RULE_LINE = re.compile(r"^[_\-=.–—\s]{3,}$")
# Not part of the document: the collector's header in saved HTML pages and a widget label of luatvietnam.vn.
NOISE_LINE = re.compile(
    r"^(?:html|Đang theo dõi|Toan van cong van lay tu trang\b.*|Toàn văn công văn lấy từ trang\b.*)$", re.IGNORECASE
)
# Glyphs pdfplumber cannot map to Unicode, mostly check boxes of forms: "(cid:13)".
CID_GLYPH = re.compile(r"\(cid:\d+\)")
ODD_PAGE_NUMBER = re.compile(r"^\d+(?![\d.)])\s*")


def strip_page_header(line: str) -> str:
    """Remove the Công báo running header; return what was printed after it on the same line."""
    match = CONG_BAO.match(line)
    if match is None:
        return line
    rest = line[match.end() :]
    if match.group("even") is None:
        rest = ODD_PAGE_NUMBER.sub("", rest, count=1)
    return rest.strip()


def clean_legal_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    lines: list[str] = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", CID_GLYPH.sub("", raw)).strip()
        if PAGE_NUMBER.match(line) or RULE_LINE.match(line) or NOISE_LINE.match(line):
            continue
        if line and not (line := strip_page_header(line)):
            continue
        previous = lines[-1] if lines else ""
        if (
            line
            and previous
            and line[0].islower()
            and not LIST_ITEM.match(line)
            and not previous.endswith(SENTENCE_END)
            and not HEADING.match(previous)
        ):
            # A line broken in the middle of a sentence (typical of PDF extraction).
            lines[-1] = f"{previous} {line}"
            continue
        lines.append(line)
    joined = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()
