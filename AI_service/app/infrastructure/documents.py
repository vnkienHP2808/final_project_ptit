"""Lấy chữ từ file văn bản, dùng chung cho nạp văn bản luật (ingestion) và nhập sản phẩm (product_import)."""

from pathlib import Path

# PDF có ít chữ hơn ngưỡng này coi là ảnh scan (không có lớp chữ)
MIN_PDF_TEXT_CHARS = 20


def docx_text(path: Path, keep_empty_cells: bool = False) -> str:
    """Đoạn văn và bảng của DOCX theo thứ tự trong file; mỗi dòng bảng nối ô bằng " | ".

    keep_empty_cells: giữ ô trống và ô liền nhau cùng chữ (bảng giá: ô Giá nhập trống, giá nhập bằng giá bán) để các
    cột không lệch; ô gộp ngang vẫn chỉ hiện một lần. Văn bản luật dùng mặc định (bỏ ô trống) như trước.
    """
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document = Document(str(path))
    except KeyError:
        # Some official DOCX downloads use Windows separators inside the ZIP.
        # Python normalizes these on Windows, but not in the Linux container.
        # Normalize package names (and supply missing optional metadata) only in
        # memory, preserving source fingerprints and reviewed transcriptions.
        from io import BytesIO
        from zipfile import ZipFile

        metadata = {
            "docProps/app.xml": b'<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"/>',
            "docProps/core.xml": b'<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"/>',
        }
        repaired = BytesIO()
        with ZipFile(path) as source, ZipFile(repaired, "w") as target:
            normalized = [name.replace("\\", "/") for name in source.namelist()]
            if len(normalized) != len(set(normalized)):
                raise ValueError("DOCX has duplicate normalized package parts") from None
            missing = set(metadata) - set(normalized)
            if not missing and normalized == source.namelist():
                raise
            for member in source.infolist():
                target.writestr(member.filename.replace("\\", "/"), source.read(member.filename))
            for name in sorted(missing):
                target.writestr(name, metadata[name])
        repaired.seek(0)
        document = Document(repaired)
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
                previous = None
                for cell in row.cells:
                    value = cell.text.strip()
                    if keep_empty_cells:
                        if cell._tc is previous:  # ô gộp ngang: python-docx trả cùng một ô cho mỗi cột lưới
                            continue
                        previous = cell._tc
                        cells.append(value)
                    elif value and (not cells or cells[-1] != value):  # merged cells repeat their text
                        cells.append(value)
                if any(cells):
                    lines.append(" | ".join(cells))
    return "\n".join(lines)
