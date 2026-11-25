"""Corpus suggestions (spec 2026-11-20-web-search §4.5): documents the web search named and the corpus lacks, for the
reviewers who maintain the corpus. Registered before the /ai/documents/{document_id} routes, which would read
"suggestions" as a document id."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.auth import Principal, require_internal_jwt, require_policy
from app.bootstrap import get_corpus_suggestions
from app.entrypoints.schemas import CorpusSuggestionItem, CorpusSuggestionPage, CorpusSuggestionPatch
from app.infrastructure.persistence.corpus_suggestion_repository import SqlAlchemyCorpusSuggestions
from app.shared.errors import NotFound

router = APIRouter(prefix="/ai/documents/suggestions", tags=["documents"],
                   dependencies=[Depends(require_policy("legal_write"))])


@router.get("", response_model=CorpusSuggestionPage)
async def list_suggestions(
    status: Literal["open", "dismissed", "ingested", "all"] = Query("open", description="all: mọi trạng thái"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    store: SqlAlchemyCorpusSuggestions = Depends(get_corpus_suggestions),
) -> dict:
    return await store.page(None if status == "all" else status, page, size)


@router.patch("/{suggestion_id}", response_model=CorpusSuggestionItem)
async def update_suggestion(
    suggestion_id: UUID,
    body: CorpusSuggestionPatch,
    principal: Principal = Depends(require_internal_jwt),
    store: SqlAlchemyCorpusSuggestions = Depends(get_corpus_suggestions),
) -> dict:
    item = await store.update(str(suggestion_id), body.status, body.note, principal.user_ref)
    if item is None:
        raise NotFound("Corpus suggestion not found")
    return item
