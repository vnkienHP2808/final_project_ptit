"""Đọc file người dùng đính kèm vào chat thành chữ (spec 2026-11-30-chat-file-attachments §3): một lần khi tải lên;
chữ được lưu theo phiên, file gốc thì không."""

import asyncio
import csv
import io
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

import pdfplumber
from openpyxl import load_workbook
from pydantic import BaseModel, ConfigDict, Field

from app.modules.tax_qa.domain.attachments import IMAGE_SUFFIXES, MAX_FILE_BYTES, MAX_FILES, MAX_TOTAL_CHARS
from app.modules.tax_qa.domain.chat import ChatFileRecord, check_owner
from app.prompts.registry import render_prompt
from app.shared.errors import InvalidInput, LLMError, NotFound, ServiceUnavailable
from app.shared.tracing import TraceContext

TEXT_SUFFIXES = (".pdf", ".docx", ".md", ".txt")
SHEET_SUFFIXES = (".xlsx", ".csv")
ACCEPTED_SUFFIXES = (*TEXT_SUFFIXES, *SHEET_SUFFIXES, *IMAGE_SUFFIXES)
READ_DEADLINE_S = 50.0  # the Java proxy waits 60 s for an upload
SHEET_STOP_CHARS = 30_001  # past the conversation's total there is no use reading on
RESAVE = {".doc": "Word (.docx)", ".xls": "Excel (.xlsx)", ".heic": "ảnh JPG hoặc PNG"}
VISION_OFF = "Đọc ảnh và PDF scan đang tắt. Hãy dùng file có chữ (PDF có chữ, Word, Excel)."
READER_REASONS = {
    "file_too_large": "File lớn hơn 10 MB.",
    "unreadable_file": "Không đọc được file (file hỏng hoặc có mật khẩu).",
    "too_many_pages": "PDF dài hơn 20 trang. Hãy tách phần cần hỏi ra file riêng.",
    "too_many_scanned_pages": "PDF scan dài hơn 5 trang. Hãy tách phần cần hỏi ra file riêng.",
    "image_too_large": "Ảnh quá lớn. Hãy lưu lại ảnh nhỏ hơn rồi đính kèm.",
    "vision_disabled": VISION_OFF,
    "scanned_pdf": VISION_OFF,
}


@dataclass(frozen=True)
class Readers:
    """The product-import readers, given by bootstrap (feature modules do not import each other): text of a PDF or
    Word file (InvalidInput scanned_pdf when a PDF has no text), a photo ready for the model, the pages of a scan."""

    upload_text: Callable[[bytes, str], str]
    prepare_image: Callable[[bytes], bytes]
    scanned_pages: Callable[[bytes], list[bytes]]


class Transcript(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=20_000)


@dataclass(frozen=True)
class ReadFile:
    kind: str  # text | sheet | image | scan
    pages: int | None
    text: str


def cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y" if value.time() == time.min else "%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return " ".join(str(value).split())


def row_line(values) -> str:
    cells = [cell(v) for v in values]
    while cells and not cells[-1]:
        cells.pop()
    return " | ".join(cells)


def xlsx_text(content: bytes) -> tuple[str, int]:
    try:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - openpyxl raises many kinds for a broken file
        raise InvalidInput(READER_REASONS["unreadable_file"], code="unreadable_file") from exc
    lines, size = [], 0
    try:
        for sheet in book.worksheets:
            lines.append(f"## Trang tính: {sheet.title}")
            for values in sheet.iter_rows(values_only=True):
                if line := row_line(values):
                    lines.append(line)
                    size += len(line) + 1
                    if size > SHEET_STOP_CHARS:
                        return "\n".join(lines), len(book.worksheets)
        return "\n".join(lines), len(book.worksheets)
    finally:
        book.close()


def decoded(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Windows-1258 writes tone marks as combining characters: compose them, or "Tiền" never matches "Tiền"
        return unicodedata.normalize("NFC", content.decode("cp1258", errors="replace"))


def csv_text(content: bytes) -> str:
    text = decoded(content)
    try:
        dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return "\n".join(line for row in csv.reader(io.StringIO(text), dialect) if (line := row_line(row)))


def pdf_pages(content: bytes) -> int:
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return len(pdf.pages)


def read_local(readers: Readers, content: bytes, suffix: str, vision: bool = True) -> ReadFile | list[bytes]:
    """Everything that needs no model; scanned pages and photos come back as images for the model to read."""
    if suffix in (".txt", ".md"):
        return ReadFile("text", None, decoded(content))
    if suffix == ".xlsx":
        text, sheets = xlsx_text(content)
        return ReadFile("sheet", sheets, text)
    if suffix == ".csv":
        return ReadFile("sheet", None, csv_text(content))
    if suffix in IMAGE_SUFFIXES:
        return [readers.prepare_image(content)]
    try:
        text = readers.upload_text(content, suffix)
    except InvalidInput as exc:
        if exc.code != "scanned_pdf":
            raise
        if not vision:  # before rendering the pages: nothing would read them
            raise InvalidInput(VISION_OFF, code="vision_disabled") from exc
        return readers.scanned_pages(content)
    return ReadFile("text", pdf_pages(content) if suffix == ".pdf" else None, text)


async def transcribe(gateway, images: list[bytes], trace=None) -> str:
    total = len(images)

    async def page(index: int) -> str:
        system, user = render_prompt("transcribe_file_image", "v1", page=index + 1, total=total)
        result = await gateway.structured_completion(
            "transcribe_file_image", system, user, Transcript, trace=trace, node_name="transcribe_file_image",
            prompt_version="v1", images=[images[index]])
        return result.text.strip()

    texts = await asyncio.gather(*(page(i) for i in range(total)))
    if total == 1:
        return texts[0]
    return "\n".join(f"--- Trang {i}/{total} ---\n{text}" for i, text in enumerate(texts, 1))


def refusal(exc: InvalidInput) -> InvalidInput:
    """The product-import readers speak English to Java; the chat shows their reason to the user in Vietnamese."""
    reason = READER_REASONS.get(exc.code)
    if reason is None:
        return exc
    return InvalidInput(reason, code="vision_disabled" if exc.code == "scanned_pdf" else exc.code)


async def read_attachment(gateway, readers: Readers, name: str, content: bytes, vision: bool,
                          trace=None) -> ReadFile:
    suffix = Path(name).suffix.lower()
    if suffix in RESAVE:
        raise InvalidInput(f"Chưa đọc được file {suffix}. Hãy lưu lại thành {RESAVE[suffix]} rồi đính kèm.",
                           code="unsupported_file")
    if suffix not in ACCEPTED_SUFFIXES:
        raise InvalidInput("Chưa đọc được loại file này. Trợ lý đọc PDF, Word (.docx), Excel (.xlsx), CSV, .md, "
                           ".txt và ảnh JPG, PNG.", code="unsupported_file")
    if len(content) > MAX_FILE_BYTES:
        raise InvalidInput(READER_REASONS["file_too_large"], code="file_too_large")
    if suffix in IMAGE_SUFFIXES and not vision:
        raise InvalidInput(VISION_OFF, code="vision_disabled")
    try:
        async with asyncio.timeout(READ_DEADLINE_S):
            # pdfplumber, python-docx, openpyxl and Pillow are synchronous and may take seconds
            local = await asyncio.to_thread(read_local, readers, content, suffix, vision)
            if isinstance(local, list):
                kind = "image" if suffix in IMAGE_SUFFIXES else "scan"
                local = ReadFile(kind, len(local), await transcribe(gateway, local, trace))
    except InvalidInput as exc:
        raise refusal(exc) from exc
    except (LLMError, TimeoutError) as exc:
        raise ServiceUnavailable("Chưa đọc được file lúc này (dịch vụ đọc ảnh lỗi hoặc quá lâu). Hãy thử lại.",
                                 code="llm_unavailable") from exc
    if not local.text.strip():
        raise InvalidInput("Không đọc được chữ nào trong file.", code="attachment_empty")
    return local


def number(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def file_out(record: ChatFileRecord) -> dict:
    """What the client sees of an attached file: never its text (spec §2.1)."""
    return {"id": record.id, "name": record.name, "kind": record.kind, "pages": record.pages, "chars": record.chars,
            "created_at": record.created_at}


def check_room(files: list[ChatFileRecord], adding: int | None = None) -> None:
    if len(files) >= MAX_FILES:
        raise InvalidInput(f"Mỗi cuộc trò chuyện gắn tối đa {MAX_FILES} file. Hãy gỡ bớt một file rồi đính kèm.",
                           code="too_many_attachments")
    free = MAX_TOTAL_CHARS - sum(f.chars for f in files)
    if adding is not None and adding > free:
        raise InvalidInput(f"File dài {number(adding)} ký tự; Trợ lý đọc tối đa {number(MAX_TOTAL_CHARS)} ký tự "
                           f"cho các file của một cuộc trò chuyện, còn trống {number(max(free, 0))}. Hãy tách phần "
                           "cần hỏi ra file riêng.", code="attachments_too_long")


def files_enabled(settings) -> bool:
    # File sources are read by the agent answer only (spec §1)
    return bool(settings.chat_files_enabled and settings.tax_qa_agent_answer_enabled)


DISABLED = "Hỏi về file đính kèm đang tắt."


class ChatFileService:
    """Attach a file to a conversation: read it once, keep its text (spec 2026-11-30-chat-file-attachments §2)."""

    def __init__(self, uow_factory, gateway, readers: Readers, vision: bool, enabled: bool) -> None:
        self.uow_factory, self.gateway, self.readers = uow_factory, gateway, readers
        self.vision, self.enabled = vision, enabled

    async def read(self, name: str, content: bytes, trace) -> ReadFile:
        return await read_attachment(self.gateway, self.readers, name, content, self.vision, trace)

    async def upload(self, session_id: str, user_id: int | None, name: str, content: bytes) -> dict:
        if not self.enabled:
            raise InvalidInput(DISABLED, code="attachments_disabled")
        async with self.uow_factory() as uow:  # the owner and the room before any model call
            chat = await uow.chat.get_session(session_id)
            if chat is not None:
                check_owner(chat, user_id)
                check_room(await uow.chat.session_files(session_id))
        trace = TraceContext(flow="chat_files", session_id=session_id)
        read = await self.read(name, content, trace)
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_or_create_session(session_id, user_id, {}, "")
            check_owner(chat, user_id)
            # one upload at a time from here to the commit: two that read the list together both found room
            await uow.chat.get_session(session_id, lock=True)
            # again: another upload may have landed while this file was being read
            check_room(await uow.chat.session_files(session_id), len(read.text))
            saved = await uow.chat.add_file(session_id, user_id, name, read.kind, read.pages, read.text)
            await uow.save_trace(trace)
            await uow.commit()
        return file_out(saved)

    async def delete(self, session_id: str, file_id: str, user_id: int | None) -> None:
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_session(session_id)
            if chat is None:
                raise NotFound("Chat session not found")
            check_owner(chat, user_id)
            if not await uow.chat.delete_file(session_id, file_id):
                raise NotFound("Không tìm thấy file đính kèm.")
            await uow.commit()
