"""Lấy chữ từ file nhập sản phẩm (spec 2026-11-27-product-import §7, §10).

txt/md đọc thẳng từ bộ nhớ (Java đã kiểm bảng mã và gửi UTF-8). docx và PDF ghi ra thư mục tạm vì pdfplumber và
python-docx đọc theo đường dẫn; thư mục bị xóa ngay khi đọc xong, kể cả khi lỗi. Ảnh chụp và PDF scan (Đợt 4) đi qua
`read_upload` sang `images.py`.
"""

import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from app.infrastructure.documents import MIN_PDF_TEXT_CHARS
from app.infrastructure.documents import docx_text as read_docx
from app.modules.product_import.images import IMAGE_SUFFIXES, prepare_image, scanned_pages
from app.shared.errors import InvalidInput

SUFFIXES = (".txt", ".md", ".docx", ".pdf")
MAX_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 20
# docx là file zip: giới hạn cỡ sau giải nén để file nén bất thường (zip bomb) không làm đầy bộ nhớ
MAX_DOCX_UNZIPPED_BYTES = 50 * 1024 * 1024


def upload_text(content: bytes, suffix: str) -> str:
    if suffix not in SUFFIXES:
        raise InvalidInput("Unsupported file type", code="unsupported_format")
    if len(content) > MAX_BYTES:
        raise InvalidInput("The file is too large", code="file_too_large", extra={"max_bytes": MAX_BYTES})
    if suffix in (".txt", ".md"):
        try:
            return content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise InvalidInput("The file is not UTF-8", code="not_utf8") from exc
    with tempfile.TemporaryDirectory(prefix="product-import-") as folder:
        path = Path(folder) / f"upload{suffix}"
        path.write_bytes(content)
        return pdf_text(path) if suffix == ".pdf" else docx_text(path)


def docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            unzipped = sum(item.file_size for item in archive.infolist())
    except zipfile.BadZipFile as exc:
        raise InvalidInput("The DOCX file cannot be read", code="unreadable_file") from exc
    if unzipped > MAX_DOCX_UNZIPPED_BYTES:
        raise InvalidInput("The DOCX file is too large when unzipped", code="file_too_large")
    try:
        # giữ ô trống để cột giá không lệch (bảng giá chỉ có giá bán: ô Giá nhập trống)
        return read_docx(path, keep_empty_cells=True)
    except Exception as exc:  # python-docx báo nhiều loại lỗi khác nhau cho file hỏng
        raise InvalidInput("The DOCX file cannot be read", code="unreadable_file") from exc


def pdf_text(path: Path) -> str:
    import pdfplumber

    try:
        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) > MAX_PDF_PAGES:
                # PDF scan dài cũng vào đây: vài trang đầu không có chữ thì báo là PDF scan, để đường đọc ảnh báo giới
                # hạn trang scan thay vì câu "dùng file Excel mẫu" của PDF chữ
                sample = "".join(page.extract_text() or "" for page in pdf.pages[:3])
                if len(sample.strip()) < MIN_PDF_TEXT_CHARS:
                    raise InvalidInput("The PDF has no text layer", code="scanned_pdf")
                raise InvalidInput("The PDF has too many pages", code="too_many_pages",
                                   extra={"max_pages": MAX_PDF_PAGES})
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    except InvalidInput:
        raise
    except Exception as exc:  # pdfminer báo nhiều loại lỗi (file hỏng, có mật khẩu)
        raise InvalidInput("The PDF file cannot be read", code="unreadable_file") from exc
    if len(text.strip()) < MIN_PDF_TEXT_CHARS:
        raise InvalidInput("The PDF has no text layer", code="scanned_pdf")
    return text


@dataclass(frozen=True)
class Upload:
    """Chữ của file (Đợt 3), hoặc ảnh cho model đọc ảnh (Đợt 4: ảnh chụp, PDF không có lớp chữ)."""

    text: str | None = None
    images: tuple[bytes, ...] = ()


def read_upload(content: bytes, suffix: str, vision: bool) -> Upload:
    if len(content) > MAX_BYTES:
        raise InvalidInput("The file is too large", code="file_too_large", extra={"max_bytes": MAX_BYTES})
    if suffix in IMAGE_SUFFIXES:
        if not vision:
            raise InvalidInput("Reading images is turned off", code="vision_disabled")
        return Upload(images=(prepare_image(content),))
    try:
        return Upload(text=upload_text(content, suffix))
    except InvalidInput as exc:
        if exc.code != "scanned_pdf" or not vision:
            raise
    return Upload(images=tuple(scanned_pages(content)))
