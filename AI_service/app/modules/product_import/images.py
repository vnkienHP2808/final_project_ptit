"""Đợt 4 (spec 2026-11-27-product-import §8): chuẩn bị ảnh chụp và trang PDF scan cho model đọc ảnh.

Ảnh được xoay theo EXIF (điện thoại chụp dọc lưu ảnh nằm ngang kèm cờ xoay), thu nhỏ còn cạnh dài LONG_SIDE điểm ảnh,
lưu lại JPEG. Lưu lại thì bỏ hết EXIF (vị trí GPS, tên máy) trước khi gửi ra ngoài. PDF scan vẽ từng trang thành ảnh,
tối đa MAX_SCAN_PAGES trang. Mọi việc làm trong bộ nhớ, không ghi file tạm.
"""

import io
import threading

from PIL import Image, ImageOps

from app.shared.errors import InvalidInput

IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png")
MAX_SCAN_PAGES = 5
# ảnh điện thoại 12–48 megapixel; lớn hơn thường là ảnh ghép hoặc file cố ý làm đầy bộ nhớ. JPEG được giải mã thu nhỏ
# ngay khi đọc (draft của Pillow), nên ảnh 48 megapixel chỉ tốn khoảng 36 MB
MAX_PIXELS = 50_000_000
# PNG phải giải mã đủ cỡ: 25 megapixel có nền trong suốt là 100 MB. Ảnh chụp màn hình cuộn dài 1080×20000 là 21,6 MP
MAX_PNG_PIXELS = 25_000_000
# đo 28/11: trang A4 50 dòng chữ 10 pt đọc đúng 50/50; ảnh lớn hơn chỉ tốn thêm token ảnh
LONG_SIDE = 2000
JPEG_QUALITY = 85
# pdfium (thư viện C của pypdfium2) không an toàn khi nhiều luồng gọi cùng lúc
_PDFIUM = threading.Lock()
# route đọc file trong asyncio.to_thread: giới hạn số ảnh giải mã cùng lúc để vài ảnh lớn không chiếm hết bộ nhớ
_DECODE = threading.BoundedSemaphore(2)


def _rgb(image: Image.Image) -> Image.Image:
    """Nền trong suốt đặt lên nền trắng: chỉ bỏ kênh alpha thì nền thành đen và chữ đen không đọc được."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        white = Image.new("RGB", rgba.size, "white")
        white.paste(rgba, mask=rgba.getchannel("A"))
        return white
    return image.convert("RGB")


def _jpeg(image: Image.Image) -> bytes:
    image = _rgb(image)
    if max(image.size) > LONG_SIDE:
        image.thumbnail((LONG_SIDE, LONG_SIDE), Image.Resampling.LANCZOS)
    # không truyền exif khi lưu, và bỏ mọi thông tin kèm (chú thích JPEG, ICC, chữ trong PNG): ảnh gửi đi chỉ còn
    # điểm ảnh
    image.info.clear()
    out = io.BytesIO()
    image.save(out, "JPEG", quality=JPEG_QUALITY)
    return out.getvalue()


def _too_large(limit: int) -> InvalidInput:
    return InvalidInput("The image is too large", code="image_too_large", extra={"max_pixels": limit})


def prepare_image(content: bytes) -> bytes:
    """Ảnh .jpg/.png người dùng tải lên thành JPEG đúng chiều, không EXIF, cạnh dài tối đa LONG_SIDE."""
    with _DECODE:
        try:
            # chỉ JPEG (kể cả MPO của một số điện thoại) và PNG; GIF, BMP, TIFF đổi đuôi không được đọc
            image = Image.open(io.BytesIO(content), formats=("JPEG", "PNG"))
            limit = MAX_PNG_PIXELS if image.format == "PNG" else MAX_PIXELS
            if image.width * image.height > limit:
                raise _too_large(limit)  # kiểm trước khi giải mã
            if image.mode not in ("RGB", "RGBA", "L", "LA", "CMYK"):
                image = _rgb(image)  # ảnh bảng màu (P), 1 bit, 16 bit: thu nhỏ trực tiếp sẽ vỡ chữ
            # thu nhỏ trước khi xoay để bản sao khi xoay là ảnh nhỏ; JPEG chưa giải mã thì được giải mã thu nhỏ luôn
            image.thumbnail((LONG_SIDE, LONG_SIDE), Image.Resampling.LANCZOS)
            image = ImageOps.exif_transpose(image)  # xoay theo cờ EXIF Orientation
        except InvalidInput:
            raise
        except Image.DecompressionBombError as exc:  # Pillow tự chặn ảnh trên ~179 megapixel ngay khi mở
            raise _too_large(MAX_PIXELS) from exc
        except Exception as exc:  # Pillow báo nhiều loại lỗi cho file hỏng, cắt dở hoặc không phải ảnh
            raise InvalidInput("The image cannot be read", code="unreadable_file") from exc
        return _jpeg(image)


def scanned_pages(content: bytes) -> list[bytes]:
    """Mỗi trang của PDF scan thành một ảnh JPEG cạnh dài khoảng LONG_SIDE điểm ảnh."""
    import pypdfium2 as pdfium

    with _PDFIUM:
        try:
            pdf = pdfium.PdfDocument(content)
        except Exception as exc:  # file hỏng, có mật khẩu
            raise InvalidInput("The PDF file cannot be read", code="unreadable_file") from exc
        try:
            if len(pdf) > MAX_SCAN_PAGES:
                raise InvalidInput("The scanned PDF has too many pages", code="too_many_scanned_pages",
                                   extra={"max_pages": MAX_SCAN_PAGES})
            pages: list[bytes] = []
            for index in range(len(pdf)):
                page = pdf[index]
                width, height = page.get_size()  # đơn vị điểm, 1/72 inch
                scale = min(LONG_SIDE / max(width, height, 1), 4.0)
                pages.append(_jpeg(page.render(scale=scale).to_pil()))
            return pages
        except InvalidInput:
            raise
        except Exception as exc:
            raise InvalidInput("The PDF file cannot be read", code="unreadable_file") from exc
        finally:
            pdf.close()
