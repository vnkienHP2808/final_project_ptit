import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, Path, Query, Response, UploadFile
from fastapi.responses import StreamingResponse

from app.auth import Principal, allowed, require_internal_jwt, require_policy
from app.bootstrap import get_chat_file_service, get_chat_service, get_idempotency_store, get_memory_service
from app.config import Settings, get_settings
from app.entrypoints.schemas import (
    ChatFeedbackRequest,
    ChatFileOut,
    ChatRequest,
    ChatResponse,
    ChatSessionPage,
    ExpertReviewRequest,
    MemoryEditRequest,
    MemorySettingsRequest,
    ReviewQueuePage,
)
from app.modules.tax_qa.application.attachments import DISABLED, ChatFileService, files_enabled
from app.modules.tax_qa.application.idempotency import IdempotencyStore, run_once
from app.modules.tax_qa.application.memory import MemoryService
from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.attachments import MAX_FILE_BYTES
from app.shared.errors import ApplicationError, InvalidInput, NotFound
from app.shared.progress import listening

log = logging.getLogger(__name__)
router = APIRouter(prefix="/ai/chat", tags=["chat"])
CHAT = [Depends(require_policy("chat"))]
REVIEW = [Depends(require_policy("chat_review"))]
DONE = object()
# A streamed turn keeps running after the user closes the page, like /ai/chat; hold it so it is not collected.
_running: set[asyncio.Task] = set()


async def submit(request: ChatRequest, idempotency_key: str | None, principal: Principal, settings: Settings,
                 service: ChatService, store: IdempotencyStore) -> dict:
    if principal.is_user and not idempotency_key:
        raise InvalidInput("Idempotency-Key header is required", code="invalid_input")
    if request.file_ids and not files_enabled(settings):
        raise InvalidInput(DISABLED, code="attachments_disabled")

    async def answer() -> dict:
        result = await service.ask(
            request.session_id,
            request.question,
            request.company_context.model_dump(exclude_none=True),
            principal.user_ref,
            request.as_of_date,
            **({"product_ids": request.product_ids} if request.product_ids else {}),
            **({"file_ids": [str(i) for i in request.file_ids]} if request.file_ids else {}),
            roles=principal.roles,
            use_memory=request.use_memory,
        )
        return ChatResponse(**result).model_dump(mode="json")

    if idempotency_key:
        return await run_once(
            store, principal.user_id, idempotency_key, request.model_dump(mode="json"), answer,
            ttl=timedelta(hours=settings.chat_idempotency_ttl_hours),
            running_timeout=timedelta(
                seconds=settings.chat_deadline_seconds + settings.chat_session_lock_margin_seconds
            ),
        )
    return await answer()


@router.post("", response_model=ChatResponse, dependencies=CHAT)
async def create_chat(
    request: ChatRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=100),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: ChatService = Depends(get_chat_service),
    store: IdempotencyStore = Depends(get_idempotency_store),
) -> dict:
    started = time.perf_counter()
    body = await submit(request, idempotency_key, principal, settings, service, store)
    response.headers["Server-Timing"] = f"chat;dur={(time.perf_counter() - started) * 1000:.3f}"
    return body


def frame(kind: str, data: dict) -> str:
    return f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/stream", dependencies=CHAT, response_class=StreamingResponse, responses={200: {
    "description": "Server-sent events: `progress` {stage} when a stage starts (understanding, searching, drafting, "
                   "checking, revising, replying), `step` {text} with one line about what a step did (made by code "
                   "from its result, never the draft answer; it belongs to the last stage sent), `delta` {text} "
                   "with the next piece of a dialogue reply as the model writes it (only while "
                   "TAX_QA_CONVERSATION_STREAM_ENABLED; the pieces joined are the answer, `result` still carries the "
                   "saved one), then `result` with "
                   "the POST /ai/chat body, or `error` {code, "
                   "detail}. A `: ping` comment comes when nothing else was sent for CHAT_STREAM_HEARTBEAT_SECONDS. "
                   "404 while CHAT_STREAM_ENABLED is off.",
    "content": {"text/event-stream": {"schema": {"type": "string"}}}}})
async def stream_chat(
    request: ChatRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=100),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: ChatService = Depends(get_chat_service),
    store: IdempotencyStore = Depends(get_idempotency_store),
) -> StreamingResponse:
    """The turn's stages as they start, then the /ai/chat body (plan 2026-11-13-chat-progress-stream)."""
    if not settings.chat_stream_enabled:
        raise NotFound("Not Found")
    queue: asyncio.Queue = asyncio.Queue()
    shown: list[str] = []

    def report(kind: str, data: dict) -> None:
        if kind == "progress":  # a stage is sent once each time it changes; every step is sent
            if shown and shown[-1] == data["stage"]:
                return
            shown.append(data["stage"])
        queue.put_nowait((kind, data))

    with listening(report):
        task = asyncio.create_task(submit(request, idempotency_key, principal, settings, service, store))
    _running.add(task)
    task.add_done_callback(_running.discard)
    task.add_done_callback(lambda _: queue.put_nowait(DONE))
    # Wait for the first stage or the end: a failure before the turn starts (key reused, session busy, wrong owner)
    # keeps its HTTP status, as on /ai/chat.
    first = await queue.get()
    if first is DONE:
        task.result()

    async def events() -> AsyncIterator[str]:
        item = first
        while item is not DONE:
            if item is not None:
                yield frame(*item)
            try:
                item = await asyncio.wait_for(queue.get(), settings.chat_stream_heartbeat_seconds)
            except TimeoutError:  # the item stays queued if it arrived as the wait ended
                item = None
                yield ": ping\n\n"
        try:
            body = task.result()
        except ApplicationError as exc:
            yield frame("error", {**exc.extra, "code": exc.code, "detail": str(exc)})
        except Exception:
            log.exception("streamed chat turn failed")
            yield frame("error", {"code": "internal_error", "detail": "Không hoàn tất được câu trả lời."})
        else:
            yield frame("result", body)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/sessions", response_model=ChatSessionPage, dependencies=CHAT)
async def list_sessions(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=50),
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.sessions(principal.user_ref, page, size)


@router.get("/review-queue", response_model=ReviewQueuePage, dependencies=REVIEW)
async def review_queue(
    status: Literal["pending", "approved", "rejected"] = "pending",
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=50),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.review_queue(status, page, size)


def memory_owner(principal: Principal) -> int:
    """Memory belongs to a person: a service principal has none."""
    if principal.user_ref is None:
        raise InvalidInput("Bộ nhớ trợ lý chỉ dành cho tài khoản người dùng.", code="memory_needs_user")
    return principal.user_ref


@router.get("/memory", dependencies=CHAT)
async def get_memory(
    principal: Principal = Depends(require_internal_jwt), memory: MemoryService = Depends(get_memory_service)
) -> dict:
    """What the assistant remembers about this account: address, notes, on/off (research 2026-11-17 §4.4)."""
    return await memory.overview(memory_owner(principal))


@router.patch("/memory/settings", dependencies=CHAT)
async def set_memory_settings(
    body: MemorySettingsRequest,
    principal: Principal = Depends(require_internal_jwt),
    memory: MemoryService = Depends(get_memory_service),
) -> dict:
    return await memory.set_enabled(memory_owner(principal), body.enabled)


@router.patch("/memory/{memory_id}", dependencies=CHAT)
async def edit_memory(
    memory_id: UUID,
    body: MemoryEditRequest,
    principal: Principal = Depends(require_internal_jwt),
    memory: MemoryService = Depends(get_memory_service),
) -> dict:
    user_id = memory_owner(principal)
    if not await memory.edit(user_id, str(memory_id), body.content):
        raise NotFound("Không thấy mục ghi nhớ này.")
    return await memory.overview(user_id)


@router.delete("/memory/{memory_id}", status_code=204, dependencies=CHAT)
async def delete_memory(
    memory_id: UUID,
    principal: Principal = Depends(require_internal_jwt),
    memory: MemoryService = Depends(get_memory_service),
) -> Response:
    if not await memory.delete(memory_owner(principal), str(memory_id)):
        raise NotFound("Không thấy mục ghi nhớ này.")
    return Response(status_code=204)


@router.delete("/memory", status_code=204, dependencies=CHAT)
async def clear_memory(
    principal: Principal = Depends(require_internal_jwt), memory: MemoryService = Depends(get_memory_service)
) -> Response:
    await memory.delete(memory_owner(principal))
    return Response(status_code=204)


@router.get("/company", dependencies=CHAT)
async def company_profile(service: ChatService = Depends(get_chat_service)) -> dict:
    """The company's tax profile (type, VAT method, main industry) for every role's assistant bar; the owner edits it
    on the ERP Doanh nghiệp page (spec 2026-11-17-company-profile-design)."""
    return await service.company_profile()


@router.get("/products", dependencies=CHAT)
async def product_catalog(service: ChatService = Depends(get_chat_service)) -> dict:
    return await service.product_catalog()


@router.post("/{session_id}/files", response_model=ChatFileOut, status_code=201, dependencies=CHAT)
async def upload_chat_file(
    session_id: str = Path(min_length=1, max_length=100),
    file: UploadFile = File(...),
    principal: Principal = Depends(require_internal_jwt),
    files: ChatFileService = Depends(get_chat_file_service),
) -> dict:
    """Đọc một file đính kèm của cuộc trò chuyện thành chữ và lưu chữ đó, không lưu file gốc (spec
    2026-11-30-chat-file-attachments §2): 201 ChatFile; 403 not_session_owner; 422 unsupported_file, file_too_large,
    vision_disabled, attachment_empty, too_many_attachments, attachments_too_long, attachments_disabled; 503
    llm_unavailable khi đọc ảnh lỗi hoặc quá 50 s."""
    content = await file.read(MAX_FILE_BYTES + 1)
    return await files.upload(session_id, principal.user_ref, file.filename or "file", content)


@router.delete("/{session_id}/files/{file_id}", status_code=204, dependencies=CHAT)
async def delete_chat_file(
    session_id: str,
    file_id: UUID,
    principal: Principal = Depends(require_internal_jwt),
    files: ChatFileService = Depends(get_chat_file_service),
) -> Response:
    """Gỡ một file khỏi cuộc trò chuyện: 204; 404 khi không có; 403 not_session_owner."""
    await files.delete(session_id, str(file_id), principal.user_ref)
    return Response(status_code=204)


@router.get("/{session_id}", dependencies=CHAT)
async def get_chat_history(
    session_id: str,
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.history(
        session_id, principal.user_ref, can_review=allowed(principal, "chat_review", settings)
    )


@router.delete("/{session_id}", status_code=204, dependencies=CHAT)
async def delete_chat_session(
    session_id: str,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> Response:
    """The owner deletes a conversation: 404 not found, 403 not_session_owner, 409 session_busy while answering."""
    await service.delete_session(session_id, principal.user_ref)
    return Response(status_code=204)


@router.post("/{session_id}/expert-review", dependencies=REVIEW)
async def expert_review(
    session_id: str,
    review: ExpertReviewRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.expert_review(
        session_id,
        str(review.message_id),
        review.reviewed_answer,
        principal.user_ref,  # chat_review is user-only, so this is never None
        review.approved,
        review.reason,
        [c.model_dump() for c in review.citations],
    )


@router.post("/{session_id}/messages/{message_id}/web-search", dependencies=CHAT)
async def search_web_for_answer(
    session_id: str,
    message_id: UUID,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    """"Tìm thêm trên web" under an answer with a "Nguồn trong kho chưa có" part: 404, 403 not_session_owner,
    409 nothing_to_search, 503 when the web is off; asked again, the stored results without a new search."""
    return await service.web_search(session_id, str(message_id), principal.user_ref)


@router.post("/{session_id}/messages/{message_id}/feedback", dependencies=CHAT)
async def record_feedback(
    session_id: str,
    message_id: UUID,
    feedback: ChatFeedbackRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.feedback(session_id, str(message_id), principal.user_ref, feedback.is_correct, feedback.note)
