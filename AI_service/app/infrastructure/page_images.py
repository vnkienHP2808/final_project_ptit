"""Ảnh gửi cho model đọc ảnh: JPEG cạnh dài LONG_SIDE, bỏ hết EXIF và thông tin kèm, và trang PDF vẽ thành ảnh.

Dùng chung cho nhập sản phẩm (product_import/images.py) và chép văn bản pháp luật scan (ingestion/ocr.py), nên chỉ có
một khóa pdfium cho cả tiến trình.
"""

import io
import threading

from PIL import Image

from app.shared.errors import InvalidInput

# đo 28/11: trang A4 50 dòng chữ 10 pt đọc đúng 50/50; ảnh lớn hơn chỉ tốn thêm token ảnh
LONG_SIDE = 2000
JPEG_QUALITY = 85
# pdfium (thư viện C của pypdfium2) không an toàn khi nhiều luồng gọi cùng lúc
PDFIUM_LOCK = threading.Lock()


def rgb(image: Image.Image) -> Image.Image:
    """Nền trong suốt đặt lên nền trắng: chỉ bỏ kênh alpha thì nền thành đen và chữ đen không đọc được."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        white = Image.new("RGB", rgba.size, "white")
        white.paste(rgba, mask=rgba.getchannel("A"))
        return white
    return image.convert("RGB")


def jpeg(image: Image.Image) -> bytes:
    image = rgb(image)
    if max(image.size) > LONG_SIDE:
        image.thumbnail((LONG_SIDE, LONG_SIDE), Image.Resampling.LANCZOS)
    # không truyền exif khi lưu, và bỏ mọi thông tin kèm (chú thích JPEG, ICC, chữ trong PNG): ảnh gửi đi chỉ còn
    # điểm ảnh
    image.info.clear()
    out = io.BytesIO()
    image.save(out, "JPEG", quality=JPEG_QUALITY)
    return out.getvalue()


def render_pages(content: bytes, max_pages: int) -> list[bytes]:
    """Vẽ từng trang PDF thành JPEG cạnh dài khoảng LONG_SIDE điểm ảnh; quá max_pages trang thì báo
    too_many_scanned_pages (văn bản pháp luật scan dùng giới hạn riêng, ingestion/ocr.py)."""
    import pypdfium2 as pdfium

    with PDFIUM_LOCK:
        try:
            pdf = pdfium.PdfDocument(content)
        except Exception as exc:  # file hỏng, có mật khẩu
            raise InvalidInput("The PDF file cannot be read", code="unreadable_file") from exc
        try:
            if len(pdf) > max_pages:
                raise InvalidInput("The scanned PDF has too many pages", code="too_many_scanned_pages",
                                   extra={"max_pages": max_pages})
            pages: list[bytes] = []
            for index in range(len(pdf)):
                page = pdf[index]
                width, height = page.get_size()  # đơn vị điểm, 1/72 inch
                scale = min(LONG_SIDE / max(width, height, 1), 4.0)
                pages.append(jpeg(page.render(scale=scale).to_pil()))
            return pages
        except InvalidInput:
            raise
        except Exception as exc:
            raise InvalidInput("The PDF file cannot be read", code="unreadable_file") from exc
        finally:
            pdf.close()
