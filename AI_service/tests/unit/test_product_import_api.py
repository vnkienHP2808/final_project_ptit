"""HTTP contract của POST /ai/product-import/map-columns (spec 2026-11-27-product-import §6, §10)."""

import asyncio
import io
import time

import httpx
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_gateway
from app.config import get_settings
from app.infrastructure.persistence.database import get_session
from app.main import app
from app.modules.product_import import api
from app.modules.product_import.application import extract
from app.shared.errors import LLMUnavailableError
from tests.conftest import FakeLLMGateway

ROWS = [["Tên SP", "Đơn vị", "VAT", "Giá mua vào", "Giá niêm yết"], ["Nước suối", "chai", "8", "4.000", "6.000"]]
CHOICE = {"header_row": 0, "name": 0, "variant_name": None, "unit": 1, "category": None, "tax": 2, "sku": None,
          "barcode": None, "cost_price": 3, "sale_price": 4, "minimum_stock": None, "description": None}


class Session:
    def __init__(self) -> None:
        self.added: list = []
        self.commits = 0

    def add_all(self, rows) -> None:
        self.added.extend(rows)

    async def commit(self) -> None:
        self.commits += 1


@pytest.fixture
def deps():
    gateway, session = FakeLLMGateway({"map_columns": CHOICE}), Session()

    async def fake_session():
        yield session

    app.dependency_overrides[get_gateway] = lambda: gateway
    app.dependency_overrides[get_session] = fake_session
    yield gateway, session
    app.dependency_overrides.pop(get_gateway, None)
    app.dependency_overrides.pop(get_session, None)


def token(*roles: str, sub: str = "7") -> str:
    return create_internal_token(get_settings(), sub, list(roles))


async def post(body: dict, bearer: str) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.post("/ai/product-import/map-columns", json=body,
                                 headers={"Authorization": f"Bearer {bearer}"})


async def test_owners_and_warehouse_staff_get_column_numbers(deps):
    for role in ("OWNER", "WAREHOUSE_STAFF"):
        response = await post({"rows": ROWS, "header_row": 0}, token(role))
        assert response.status_code == 200
        assert response.json() == {"header_row": 0, "columns": {
            "NAME": 0, "UNIT": 1, "TAX": 2, "COST_PRICE": 3, "SALE_PRICE": 4}}


async def test_other_roles_and_service_tokens_are_refused(deps):
    assert (await post({"rows": ROWS}, token("CASHIER"))).status_code == 403
    assert (await post({"rows": ROWS}, token("OWNER", sub="ai-service"))).status_code == 403
    assert deps[0].calls == []


async def test_the_call_is_saved_as_a_trace_for_the_usage_page(deps):
    await post({"rows": ROWS}, token("OWNER"))
    session = deps[1]
    assert session.commits == 1
    assert [(row.flow, row.node_name) for row in session.added] == [("product_import", "map_columns")]


@pytest.mark.parametrize("body", [
    {"rows": []},
    {"rows": [["a"]] * 16},
    {"rows": [["x" * 101]]},
    {"rows": [["a"] * 51]},
    {"rows": ROWS, "header_row": 2},
])
async def test_requests_over_the_limits_are_refused(deps, body):
    assert (await post(body, token("OWNER"))).status_code == 422
    assert deps[0].calls == []


async def test_a_model_failure_is_503(deps):
    async def fail(*args, **kwargs):
        raise LLMUnavailableError("both models failed")

    deps[0].structured_completion = fail
    response = await post({"rows": ROWS}, token("OWNER"))
    assert response.status_code == 503
    assert response.json()["code"] == "llm_unavailable"


EXTRACTED = {"name": "Nước suối", "variant_name": None, "unit": "chai", "category": None, "tax": "8%", "sku": None,
             "barcode": None, "cost_price": 4000.0, "sale_price": 6000.0, "minimum_stock": None, "description": None}


async def post_file(name: str, content: bytes, bearer: str) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.post("/ai/product-import/extract", files={"file": (name, content)},
                                 headers={"Authorization": f"Bearer {bearer}"})


async def test_extract_reads_the_file_and_saves_the_trace(deps):
    gateway, session = deps
    gateway.set("extract_products", {"rows": [EXTRACTED]})
    response = await post_file("upload.md", "| Nước suối | chai | 8% | 4.000 | 6.000 |".encode(),
                               token("WAREHOUSE_STAFF"))
    assert response.status_code == 200
    assert response.json() == {"rows": [EXTRACTED]}
    assert "Nước suối | chai" in gateway.calls[0]["user"]
    assert session.commits == 1
    assert session.added[0].flow == "product_import"


async def test_extract_is_for_owners_and_warehouse_staff_only(deps):
    response = await post_file("upload.md", "Nước suối".encode(), token("CASHIER"))
    assert response.status_code == 403


async def test_extract_model_failure_is_503(deps):
    gateway, _ = deps

    def fail(user):
        raise LLMUnavailableError("down")

    gateway.set("extract_products", fail)
    response = await post_file("upload.md", "Nước suối 6.000".encode(), token("OWNER"))
    assert response.status_code == 503
    assert response.json()["code"] == "llm_unavailable"


async def test_extract_file_problems_are_422_with_a_code(deps):
    assert (await post_file("upload.doc", b"x", token("OWNER"))).json()["code"] == "unsupported_format"
    broken = await post_file("upload.png", b"not a png", token("OWNER"))
    assert broken.status_code == 422
    assert broken.json()["code"] == "unreadable_file"


def photo_bytes() -> bytes:
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (900, 600), "white").save(out, "JPEG")
    return out.getvalue()


def scanned_pdf_bytes(pages: int) -> bytes:
    from PIL import Image

    sheets = [Image.new("RGB", (1240, 1754), "white") for _ in range(pages)]
    out = io.BytesIO()
    sheets[0].save(out, "PDF", save_all=True, append_images=sheets[1:], resolution=150)
    return out.getvalue()


async def test_extract_reads_a_photo_with_the_vision_route(deps):
    gateway, session = deps
    gateway.set("extract_products_image", {"rows": [EXTRACTED]})
    response = await post_file("upload.jpg", photo_bytes(), token("WAREHOUSE_STAFF"))
    assert response.status_code == 200
    assert response.json() == {"rows": [EXTRACTED]}
    assert gateway.calls[0]["task"] == "extract_products_image"
    assert len(gateway.calls[0]["images"]) == 1
    assert gateway.calls[0]["images"][0][:3] == b"\xff\xd8\xff"
    assert session.added[0].flow == "product_import"


async def test_extract_reads_a_scanned_pdf_page_by_page(deps):
    gateway, _ = deps
    gateway.set("extract_products_image", {"rows": [EXTRACTED]})
    response = await post_file("upload.pdf", scanned_pdf_bytes(2), token("OWNER"))
    assert response.status_code == 200
    assert len(response.json()["rows"]) == 2
    assert [len(call["images"]) for call in gateway.calls] == [1, 2]
    six = await post_file("upload.pdf", scanned_pdf_bytes(6), token("OWNER"))
    assert six.status_code == 422
    assert six.json()["code"] == "too_many_scanned_pages"


async def test_extract_with_vision_off_keeps_the_scanned_pdf_error_and_refuses_photos(deps, monkeypatch):
    monkeypatch.setattr(get_settings(), "model_vision", "")
    scanned = await post_file("upload.pdf", scanned_pdf_bytes(1), token("OWNER"))
    assert scanned.status_code == 422
    assert scanned.json()["code"] == "scanned_pdf"
    photo = await post_file("upload.png", photo_bytes(), token("OWNER"))
    assert photo.status_code == 422
    assert photo.json()["code"] == "vision_disabled"


LINES = "".join(f"Hàng {i} | gói | {i}.000 | {i}.500\n" for i in range(1, 30))


async def test_map_columns_stops_at_the_java_deadline_and_cancels_the_model_call(deps, monkeypatch):
    monkeypatch.setattr(api, "MAP_COLUMNS_DEADLINE_S", 0.1)
    cancelled = []

    async def hang(*args, **kwargs):
        try:
            await asyncio.sleep(3)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    deps[0].structured_completion = hang
    started = time.perf_counter()
    response = await post({"rows": ROWS}, token("OWNER"))
    assert response.status_code == 503
    assert response.json()["code"] == "llm_unavailable"
    assert time.perf_counter() - started < 2
    assert cancelled


async def test_extract_stops_at_the_java_deadline_and_keeps_the_finished_calls_trace(deps, monkeypatch):
    monkeypatch.setattr(api, "EXTRACT_DEADLINE_S", 0.3)
    monkeypatch.setattr(extract, "CHUNK_CHARS", 200)
    gateway, session = deps
    gateway.set("extract_products", {"rows": [EXTRACTED]})
    real = gateway.structured_completion
    cancelled = []

    async def later_chunks_hang(task, system, user, schema, **kwargs):
        if "<dau_file>" in user:
            try:
                await asyncio.sleep(3)
            except asyncio.CancelledError:
                cancelled.append(task)
                raise
        return await real(task, system, user, schema, **kwargs)

    gateway.structured_completion = later_chunks_hang
    started = time.perf_counter()
    response = await post_file("upload.md", LINES.encode(), token("OWNER"))
    assert response.status_code == 503
    assert response.json()["code"] == "llm_unavailable"
    assert time.perf_counter() - started < 2
    assert cancelled
    assert session.commits == 1  # lượt đoạn đầu đã xong vẫn được lưu cho trang chi phí
