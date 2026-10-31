import time
from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response

from app.auth import Principal, allowed, require_internal_jwt, require_policy
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import Settings, get_settings
from app.entrypoints.schemas import (
    ChatFeedbackRequest,
    ChatRequest,
    ChatResponse,
    ChatSessionPage,
    ExpertReviewRequest,
    ReviewQueuePage,
)
from app.modules.tax_qa.application.idempotency import IdempotencyStore, run_once
from app.modules.tax_qa.application.service import ChatService
from app.shared.errors import InvalidInput

router = APIRouter(prefix="/ai/chat", tags=["chat"])
CHAT = [Depends(require_policy("chat"))]
REVIEW = [Depends(require_policy("chat_review"))]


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
    if principal.is_user and not idempotency_key:
        raise InvalidInput("Idempotency-Key header is required", code="invalid_input")
    started = time.perf_counter()

    async def answer() -> dict:
        result = await service.ask(
            request.session_id,
            request.question,
            request.company_context.model_dump(exclude_none=True),
            principal.user_ref,
            request.as_of_date,
            **({"product_ids": request.product_ids} if request.product_ids else {}),
        )
        return ChatResponse(**result).model_dump(mode="json")

    if idempotency_key:
        body = await run_once(
            store, principal.user_id, idempotency_key, request.model_dump(mode="json"), answer,
            ttl=timedelta(hours=settings.chat_idempotency_ttl_hours),
            running_timeout=timedelta(
                seconds=settings.chat_deadline_seconds + settings.chat_session_lock_margin_seconds
            ),
        )
    else:
        body = await answer()
    response.headers["Server-Timing"] = f"chat;dur={(time.perf_counter() - started) * 1000:.3f}"
    return body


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


@router.get("/products", dependencies=CHAT)
async def product_catalog(service: ChatService = Depends(get_chat_service)) -> dict:
    return await service.product_catalog()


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


@router.post("/{session_id}/messages/{message_id}/feedback", dependencies=CHAT)
async def record_feedback(
    session_id: str,
    message_id: UUID,
    feedback: ChatFeedbackRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.feedback(session_id, str(message_id), principal.user_ref, feedback.is_correct, feedback.note)
