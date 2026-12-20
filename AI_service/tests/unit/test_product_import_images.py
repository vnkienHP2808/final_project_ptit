"""Đợt 4 (spec 2026-11-27-product-import §8): ảnh chụp và trang PDF scan thành ảnh JPEG gửi model đọc ảnh."""

import io
from concurrent.futures import ThreadPoolExecutor

import pytest
from PIL import Image

from app.modules.product_import import images
from app.modules.product_import.images import prepare_image, scanned_pages
from app.shared.errors import InvalidInput

ORIENTATION = 0x0112
MAKE = 0x010F


def jpeg(image: Image.Image, exif: Image.Exif | None = None) -> bytes:
    out = io.BytesIO()
    if exif is None:
        image.save(out, "JPEG")
    else:
        image.save(out, "JPEG", exif=exif.tobytes())
    return out.getvalue()


def png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def scanned_pdf(pages: int) -> bytes:
    """PDF chỉ có ảnh (như máy scan), không có lớp chữ."""
    sheets = [Image.new("RGB", (1240, 1754), "white") for _ in range(pages)]
    out = io.BytesIO()
    sheets[0].save(out, "PDF", save_all=True, append_images=sheets[1:], resolution=150)
    return out.getvalue()


def code_of(call) -> str:
    with pytest.raises(InvalidInput) as error:
        call()
    return error.value.code


def test_phone_photo_is_turned_upright_shrunk_and_sent_without_exif():
    photo = Image.new("RGB", (4000, 3000), (0, 0, 255))
    photo.paste((255, 0, 0), (0, 0, 2000, 3000))  # nửa trái đỏ
    exif = Image.Exif()
    exif[ORIENTATION] = 6  # điện thoại chụp dọc: khi hiện phải xoay 90° theo chiều kim đồng hồ
    exif[MAKE] = "PhoneMaker"

    result = Image.open(io.BytesIO(prepare_image(jpeg(photo, exif))))

    assert result.format == "JPEG"
    assert result.size == (1500, 2000)
    assert len(result.getexif()) == 0
    top, bottom = result.getpixel((750, 300)), result.getpixel((750, 1700))
    assert top[0] > 200 and top[2] < 60  # nửa trái đỏ thành nửa trên sau khi xoay
    assert bottom[2] > 200 and bottom[0] < 60


def test_png_with_transparency_becomes_jpeg_and_small_images_keep_their_size():
    result = Image.open(io.BytesIO(prepare_image(png(Image.new("RGBA", (800, 600), (0, 0, 0, 0))))))
    assert result.format == "JPEG"
    assert result.size == (800, 600)


def test_broken_and_oversized_images_get_codes(monkeypatch):
    assert code_of(lambda: prepare_image(b"not an image")) == "unreadable_file"
    assert code_of(lambda: prepare_image(jpeg(Image.new("RGB", (64, 64), "white"))[:200])) == "unreadable_file"
    monkeypatch.setattr(images, "MAX_PIXELS", 100)
    assert code_of(lambda: prepare_image(jpeg(Image.new("RGB", (20, 20))))) == "image_too_large"


def test_png_has_a_lower_pixel_limit_because_it_cannot_be_decoded_shrunk(monkeypatch):
    monkeypatch.setattr(images, "MAX_PIXELS", 10_000)
    monkeypatch.setattr(images, "MAX_PNG_PIXELS", 100)
    assert code_of(lambda: prepare_image(png(Image.new("RGB", (20, 20))))) == "image_too_large"
    assert Image.open(io.BytesIO(prepare_image(jpeg(Image.new("RGB", (20, 20)))))).size == (20, 20)


def test_large_photo_is_shrunk_before_it_is_turned_upright(monkeypatch):
    # xoay ảnh tạo một bản sao: làm trên ảnh đã thu nhỏ, không trên ảnh 12 megapixel (JPEG còn được giải mã thu nhỏ)
    seen = []
    original = images.ImageOps.exif_transpose

    def spy(image, **kwargs):
        seen.append(image.size)
        return original(image, **kwargs)

    monkeypatch.setattr(images.ImageOps, "exif_transpose", spy)
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    result = Image.open(io.BytesIO(prepare_image(jpeg(Image.new("RGB", (4000, 3000), "white"), exif))))
    assert seen and max(seen[0]) <= images.LONG_SIDE
    assert result.size == (1500, 2000)


def test_jpeg_comments_are_not_sent():
    out = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(out, "JPEG", comment=b"Chu shop 0912 000 111")
    result = prepare_image(out.getvalue())
    assert b"0912" not in result
    assert "comment" not in Image.open(io.BytesIO(result)).info


def test_only_jpeg_and_png_are_read():
    out = io.BytesIO()
    Image.new("RGB", (32, 32), "white").save(out, "GIF")
    assert code_of(lambda: prepare_image(out.getvalue())) == "unreadable_file"


def test_transparent_background_becomes_white_so_black_text_stays_readable():
    image = Image.new("RGBA", (100, 40), (0, 0, 0, 0))
    image.paste((0, 0, 0, 255), (10, 10, 30, 30))  # chữ đen trên nền trong suốt
    result = Image.open(io.BytesIO(prepare_image(png(image))))
    assert min(result.getpixel((80, 20))) > 240
    assert max(result.getpixel((20, 20))) < 40


def test_at_most_two_images_are_decoded_at_once(monkeypatch):
    # mỗi ảnh lớn có thể tốn vài trăm MB khi giải mã; route đọc file trong asyncio.to_thread
    import threading
    import time

    lock, running, peak = threading.Lock(), [0], [0]
    original = images._jpeg

    def slow(image):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.05)
        with lock:
            running[0] -= 1
        return original(image)

    monkeypatch.setattr(images, "_jpeg", slow)
    photo = jpeg(Image.new("RGB", (64, 64), "white"))
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda _: prepare_image(photo), range(6)))
    assert peak[0] <= 2


def test_scanned_pdf_pages_become_jpeg_images_with_a_2000_pixel_long_side():
    pages = scanned_pages(scanned_pdf(2))
    assert len(pages) == 2
    for page in pages:
        image = Image.open(io.BytesIO(page))
        assert image.format == "JPEG"
        assert abs(max(image.size) - images.LONG_SIDE) <= 2


def test_scanned_pdf_limits_and_broken_files():
    assert code_of(lambda: scanned_pages(scanned_pdf(images.MAX_SCAN_PAGES + 1))) == "too_many_scanned_pages"
    assert code_of(lambda: scanned_pages(b"%PDF-1.4 broken")) == "unreadable_file"


def test_scanned_pages_can_run_from_several_threads():
    # pdfium không an toàn khi nhiều luồng gọi cùng lúc; route đọc file trong asyncio.to_thread
    pdf = scanned_pdf(2)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: scanned_pages(pdf), range(8)))
    assert all(len(pages) == 2 for pages in results)
