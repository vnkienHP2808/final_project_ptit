"""Nhập sản phẩm (spec 2026-11-27-product-import §6–§8): map-columns (Đợt 2), extract (Đợt 3–4). Chỉ Java gọi, bằng JWT
của người dùng."""

import asyncio
import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_policy
from app.bootstrap import get_gateway
from app.config import get_settings
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.traces import trace_rows
from app.modules.product_import.application.columns import map_columns
from app.modules.product_import.application.extract import ExtractedRow, extract_image_rows, extract_rows
from app.modules.product_import.files import MAX_BYTES, read_upload
from app.shared.errors import LLMError, ServiceUnavailable
from app.shared.tracing import TraceContext

log = logging.getLogger(__name__)

router = APIRouter(prefix="/ai/product-import", tags=["product-import"],
                   dependencies=[Depends(require_policy("product_import"))])

Cell = Annotated[str, Field(max_length=100)]

# Java thôi chờ map-columns sau 15 s (ai.http.default-read-timeout-ms) và extract sau 60 s (upload-read-timeout-ms).
# Quá hạn thì dừng hẳn: hủy lượt đang gọi, không thử lại, không gọi model dự phòng, vì không còn ai nhận kết quả.
MAP_COLUMNS_DEADLINE_S = 14.0
EXTRACT_DEADLINE_S = 55.0


class MapColumnsRequest(BaseModel):
    rows: list[Annotated[list[Cell], Field(max_length=50)]] = Field(min_length=1, max_length=15)
    header_row: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def header_inside_rows(self):
        if self.header_row is not None and self.header_row >= len(self.rows):
            raise ValueError("header_row is outside rows")
        return self


class MapColumnsResponse(BaseModel):
    header_row: int
    columns: dict[str, int]


async def save_trace(session: AsyncSession, trace: TraceContext) -> None:
    """Lưu lượt gọi model để trang chi phí (/ai/admin/usage) đếm được; lưu hỏng không làm hỏng câu trả lời."""
    if not trace.events:
        return
    try:
        session.add_all(trace_rows(trace))
        await session.commit()
    except SQLAlchemyError as exc:
        log.warning("product import trace not saved: %s", exc)


@router.post("/map-columns", response_model=MapColumnsResponse)
async def map_columns_route(
    body: MapColumnsRequest,
    gateway=Depends(get_gateway),
    session: AsyncSession = Depends(get_session),
) -> dict:
    trace = TraceContext(flow="product_import")
    try:
        async with asyncio.timeout(MAP_COLUMNS_DEADLINE_S):
            return await map_columns(gateway, body.rows, body.header_row, trace)
    except LLMError as exc:
        log.warning("column mapping failed: %s", exc)
        raise ServiceUnavailable("Column mapping is unavailable", code="llm_unavailable") from exc
    except TimeoutError as exc:
        log.warning("column mapping stopped after %.0f s: Java no longer waits", MAP_COLUMNS_DEADLINE_S)
        raise ServiceUnavailable("Column mapping timed out", code="llm_unavailable") from exc
    finally:
        await save_trace(session, trace)


class ExtractResponse(BaseModel):
    rows: list[ExtractedRow]


@router.post("/extract", response_model=ExtractResponse)
async def extract_route(
    file: UploadFile = File(...),
    gateway=Depends(get_gateway),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Đọc file ra các dòng sản phẩm nháp: md/docx/PDF có chữ, .txt gõ tay (Đợt 3), ảnh .jpg/.png và PDF scan (Đợt 4).
    Java gửi UTF-8 cho txt/md."""
    content = await file.read(MAX_BYTES + 1)
    suffix = Path(file.filename or "").suffix.lower()
    trace = TraceContext(flow="product_import")
    try:
        async with asyncio.timeout(EXTRACT_DEADLINE_S):
            # pdfplumber, python-docx, Pillow, pdfium chạy đồng bộ và có thể mất vài giây: chạy ngoài vòng sự kiện
            upload = await asyncio.to_thread(read_upload, content, suffix, bool(get_settings().model_vision))
            if upload.images:
                return {"rows": await extract_image_rows(gateway, list(upload.images), trace)}
            return {"rows": await extract_rows(gateway, upload.text, trace)}
    except LLMError as exc:
        log.warning("product extraction failed: %s", exc)
        raise ServiceUnavailable("Product extraction is unavailable", code="llm_unavailable") from exc
    except TimeoutError as exc:
        log.warning("product extraction stopped after %.0f s: Java no longer waits", EXTRACT_DEADLINE_S)
        raise ServiceUnavailable("Product extraction timed out", code="llm_unavailable") from exc
    finally:
        await save_trace(session, trace)
