"""Text extraction for legal documents (PDF with a text layer, DOCX, HTML). OCR is out of scope."""

from pathlib import Path

from app.modules.ingestion.reviewed_transcriptions import reviewed_transcription

SUPPORTED = {".pdf", ".docx", ".html", ".htm"}
MIN_PDF_TEXT_CHARS = 20


class IngestionError(Exception):
    def __init__(self, code: str, message: str | None = None) -> None:
        super().__init__(message or code)
        self.code = code


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise IngestionError("unsupported_format", f"Unsupported legal document format: {suffix}")
    if suffix == ".pdf":
        return _extract_pdf(path)
    if suffix == ".docx":
        return reviewed_transcription(path, _extract_docx(path))
    return _extract_html(path)


def _extract_pdf(path: Path) -> str:
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        pages = [(page.extract_text() or "") for page in pdf.pages]
    text = "\n".join(pages)
    if len(text.strip()) < MIN_PDF_TEXT_CHARS:
        raise IngestionError("scanned_pdf", "PDF has no text layer (scanned image); OCR is not supported")
    return text


def _extract_docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    lines: list[str] = []
    for element in document.element.body.iterchildren():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "p":
            text = Paragraph(element, document).text.strip()
            if text:
                lines.append(text)
        elif tag == "tbl":
            for row in Table(element, document).rows:
                cells: list[str] = []
                for cell in row.cells:
                    value = cell.text.strip()
                    if value and (not cells or cells[-1] != value):  # merged cells repeat their text
                        cells.append(value)
                if cells:
                    lines.append(" | ".join(cells))
    return "\n".join(lines)


HTML_BLOCKS = [
    "p", "div", "li", "tr", "table", "section", "article", "blockquote", "pre", "ul", "ol", "dd", "dt",
    "h1", "h2", "h3", "h4", "h5", "h6", "title",
]  # fmt: skip


def _extract_html(path: Path) -> str:
    """Line breaks only at block elements and <br>: links and bold text inside a sentence stay on its line
    (otherwise a hyperlinked "Điều 42" becomes a line that looks like an article heading)."""
    import re

    from bs4 import BeautifulSoup, NavigableString

    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript", "form"]):
        tag.decompose()
    for string in soup.find_all(string=True):
        string.replace_with(NavigableString(re.sub(r"\s+", " ", str(string))))
    for br in soup.find_all("br"):
        br.replace_with(NavigableString("\n"))
    for cell in soup.find_all(["td", "th"]):
        cell.append(NavigableString(" | "))
    for block in soup.find_all(HTML_BLOCKS):
        block.insert(0, NavigableString("\n"))
        block.append(NavigableString("\n"))
    lines = [re.sub(r"(?:\s*\|\s*)+$", "", re.sub(r"\s+", " ", line)).strip() for line in soup.get_text().splitlines()]
    return "\n".join(line for line in lines if line and line != "|")
