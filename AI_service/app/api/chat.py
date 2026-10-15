from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.schemas import ChatFeedbackRequest, ChatRequest, ChatResponse, ExpertReviewRequest
from app.auth import Principal, require_internal_jwt
from app.dependencies import get_chat_service
from app.services.chat import ChatService

router = APIRouter(prefix="/ai/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def create_chat(
    request: ChatRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    result = await service.ask(
        request.session_id, request.question, request.company_context.model_dump(exclude_none=True), principal.user_ref
    )
    return ChatResponse(**result)


@router.get("/{session_id}")
async def get_chat_history(
    session_id: str,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.history(session_id, principal.user_ref)


@router.post("/{session_id}/expert-review")
async def expert_review(
    session_id: str, review: ExpertReviewRequest, service: ChatService = Depends(get_chat_service)
) -> dict:
    return await service.expert_review(
        session_id,
        str(review.message_id),
        review.reviewed_answer,
        review.reviewer_id,
        review.approved,
        review.reason,
        [c.model_dump() for c in review.citations],
    )


@router.post("/{session_id}/messages/{message_id}/feedback")
async def record_feedback(
    session_id: str,
    message_id: UUID,
    feedback: ChatFeedbackRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.feedback(session_id, str(message_id), principal.user_ref, feedback.is_correct, feedback.note)
