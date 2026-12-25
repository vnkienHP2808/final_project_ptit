"""Chat records and access/legal-basis rules used by the application."""

from dataclasses import dataclass
from datetime import date, datetime

from app.shared.errors import AccessDenied, Conflict, InvalidInput


@dataclass(frozen=True)
class SessionRecord:
    id: str
    user_id: int | None
    title: str | None
    status: str
    company_context: dict | None


@dataclass(frozen=True)
class MessageRecord:
    id: str
    session_id: str
    role: str
    content: str
    review_status: str
    reply_to_message_id: str | None


@dataclass(frozen=True)
class LegalBasis:
    content: str
    chunk_status: str
    document_status: str
    chunk_effective_from: date | None
    chunk_effective_to: date | None
    document_effective_from: date | None
    document_effective_to: date | None


def check_owner(chat: SessionRecord, user_id: int | None, *, reviewer: bool = False) -> None:
    """user_id None is a service principal; sessions with user_id NULL belong to service principals."""
    if chat.user_id == user_id:
        return
    if reviewer and user_id is not None:
        return
    raise AccessDenied("Chat session belongs to another user", code="not_session_owner")


def check_legal_basis(basis: LegalBasis | None, quote: str, today: date) -> None:
    if (
        basis is None
        or basis.chunk_status != "active"
        or basis.document_status != "active"
        or any(start and start > today for start in (basis.chunk_effective_from, basis.document_effective_from))
        or any(end and end <= today for end in (basis.chunk_effective_to, basis.document_effective_to))
    ):
        raise Conflict("Legal basis is no longer active; revise the answer and its citations")
    if not quote.strip() or quote not in basis.content:
        raise InvalidInput("Citation quote must belong to its source chunk")


@dataclass(frozen=True)
class ChatFileRecord:
    """A file attached to a conversation, as the text read from it (spec 2026-11-30-chat-file-attachments §2.2)."""

    id: str
    session_id: str
    user_id: int | None
    name: str
    kind: str
    pages: int | None
    chars: int
    content: str
    created_at: datetime
