"""Corpus suggestions API (spec 2026-11-20-web-search §4.5): reviewers only, not caught by /ai/documents/{id}."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_corpus_suggestions
from app.config import get_settings
from app.main import app

ID = "44444444-4444-4444-4444-444444444444"
NOW = datetime(2026, 11, 20, tzinfo=UTC)
ITEM = {"id": ID, "document_number": "20/2026/TT-BTC", "title": "Thông tư 20/2026/TT-BTC", "url": "https://vbpl.vn/a",
        "domain": "vbpl.vn", "kind": "official", "seen_count": 3, "first_seen_at": NOW, "last_seen_at": NOW,
        "status": "open", "handled_by": None, "handled_at": None, "note": None}


@pytest.fixture
def store():
    fake = SimpleNamespace(page=AsyncMock(return_value={"items": [ITEM], "page": 1, "size": 20, "total": 1}),
                           update=AsyncMock(return_value={**ITEM, "status": "dismissed", "handled_by": 7}))
    app.dependency_overrides[get_corpus_suggestions] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_corpus_suggestions, None)


async def call(method, path, *roles, **kwargs):
    headers = {"Authorization": f"Bearer {create_internal_token(get_settings(), '7', list(roles))}"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.request(method, path, headers=headers, **kwargs)


async def test_a_reviewer_lists_the_open_suggestions_by_default(store):
    reply = await call("GET", "/ai/documents/suggestions", "TAX_REVIEWER")
    assert reply.status_code == 200 and reply.json()["items"][0]["document_number"] == "20/2026/TT-BTC"
    store.page.assert_awaited_once_with("open", 1, 20)
    await call("GET", "/ai/documents/suggestions?status=all&page=2&size=5", "OWNER")
    store.page.assert_awaited_with(None, 2, 5)


@pytest.mark.parametrize("role", ["ACCOUNTANT", "SALES", "CASHIER"])
async def test_other_roles_are_refused(store, role):
    assert (await call("GET", "/ai/documents/suggestions", role)).status_code == 403
    assert (await call("PATCH", f"/ai/documents/suggestions/{ID}", role, json={"status": "dismissed"})).status_code \
        == 403
    store.page.assert_not_awaited()


async def test_a_reviewer_closes_a_suggestion_and_the_reviewer_is_recorded(store):
    reply = await call("PATCH", f"/ai/documents/suggestions/{ID}", "TAX_REVIEWER",
                       json={"status": "dismissed", "note": "không liên quan"})
    assert reply.status_code == 200 and reply.json()["status"] == "dismissed"
    store.update.assert_awaited_once_with(ID, "dismissed", "không liên quan", 7)


@pytest.mark.parametrize("body", [{"status": "open"}, {"status": "deleted"}, {}, {"status": "ingested",
                                                                                   "note": "x" * 2001}])
async def test_only_dismissed_or_ingested_with_a_short_note_is_accepted(store, body):
    assert (await call("PATCH", f"/ai/documents/suggestions/{ID}", "OWNER", json=body)).status_code == 422
    store.update.assert_not_awaited()


async def test_an_unknown_suggestion_is_404(store):
    store.update.return_value = None
    assert (await call("PATCH", f"/ai/documents/suggestions/{ID}", "OWNER", json={"status": "ingested"})
            ).status_code == 404


async def test_the_suggestions_route_is_not_read_as_a_document_id(store):
    reply = await call("GET", "/ai/documents/suggestions?status=dismissed", "OWNER")
    assert reply.status_code == 200
    store.page.assert_awaited_once_with("dismissed", 1, 20)
