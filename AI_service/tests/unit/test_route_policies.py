"""Every /ai route carries exactly one role policy, the one in spec 3.4, and refuses requests without a JWT."""

import re
from typing import Any

import httpx
import pytest
from fastapi.routing import APIRoute

from app.main import app

EXPECTED = {
    ("POST", "/ai/chat"): "chat",
    ("POST", "/ai/chat/stream"): "chat",
    ("GET", "/ai/chat/products"): "chat",
    ("GET", "/ai/chat/sessions"): "chat",
    ("GET", "/ai/chat/review-queue"): "chat_review",
    ("GET", "/ai/chat/company"): "chat",  # the company tax profile for every role (17/11)
    ("GET", "/ai/chat/memory"): "chat",  # per-account memory (research 2026-11-17)
    ("PATCH", "/ai/chat/memory/settings"): "chat",
    ("PATCH", "/ai/chat/memory/{memory_id}"): "chat",
    ("DELETE", "/ai/chat/memory/{memory_id}"): "chat",
    ("DELETE", "/ai/chat/memory"): "chat",
    ("GET", "/ai/chat/{session_id}"): "chat",
    ("DELETE", "/ai/chat/{session_id}"): "chat",  # the owner deletes a conversation (16/11)
    # spec 2026-11-30-chat-file-attachments §2: the owner attaches and removes the files a conversation asks about
    ("POST", "/ai/chat/{session_id}/files"): "chat",
    ("DELETE", "/ai/chat/{session_id}/files/{file_id}"): "chat",
    ("POST", "/ai/chat/{session_id}/messages/{message_id}/feedback"): "chat",
    ("POST", "/ai/chat/{session_id}/messages/{message_id}/web-search"): "chat",  # "Tìm thêm trên web" (23/11)
    ("POST", "/ai/chat/{session_id}/expert-review"): "chat_review",
    ("GET", "/ai/jobs"): "jobs",
    ("POST", "/ai/documents"): "legal_write",
    ("POST", "/ai/documents/upload"): "legal_write",
    ("POST", "/ai/documents/inspect"): "legal_write",
    ("GET", "/ai/documents/{document_id}/status"): "legal_read",
    ("GET", "/ai/documents/{document_id}/validity"): "legal_read",
    ("GET", "/ai/documents"): "legal_read",
    ("GET", "/ai/documents/{document_id}"): "legal_read",
    ("PATCH", "/ai/documents/{document_id}"): "legal_write",
    ("DELETE", "/ai/documents/{document_id}"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions"): "legal_write",
    ("PUT", "/ai/documents/{document_id}/relations"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions/{version_id}/publish"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions/{version_id}/reject"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions/{version_id}/restore"): "legal_write",
    ("POST", "/ai/documents/{document_id}/withdraw"): "legal_write",
    ("POST", "/ai/documents/{document_id}/reinstate"): "legal_write",
    ("GET", "/ai/documents/{document_id}/versions/{version_id}/preview"): "legal_read",
    ("GET", "/ai/documents/{document_id}/chunks"): "legal_read",
    ("GET", "/ai/documents/{document_id}/reading"): "legal_read",
    ("GET", "/ai/documents/{document_id}/versions/{version_id}/file"): "legal_read",
    ("GET", "/ai/documents/suggestions"): "legal_write",  # spec 2026-11-20-web-search: reviewers only
    ("GET", "/ai/actions/{action_id}"): "chat",  # spec 2026-11-21-agent-confirmed-actions: the session owner
    ("POST", "/ai/actions/{action_id}/dismiss"): "chat",
    ("POST", "/ai/actions/{action_id}/claim"): "actions",  # Java only; the store checks the kind's roles
    ("POST", "/ai/actions/{action_id}/result"): "actions",
    ("PATCH", "/ai/documents/suggestions/{suggestion_id}"): "legal_write",
    ("GET", "/ai/admin/audit"): "legal_read",
    ("POST", "/ai/tax/check"): "tax",
    ("POST", "/ai/tax/scan"): "tax",
    ("GET", "/ai/alerts"): "tax",
    ("GET", "/ai/alerts/{alert_id}"): "tax",
    ("POST", "/ai/alerts/{alert_id}/feedback"): "tax",
    ("GET", "/ai/jobs/{job_id}"): "jobs",
    ("GET", "/ai/admin/usage"): "admin_usage",
    ("POST", "/ai/product-import/map-columns"): "product_import",  # spec 2026-11-27-product-import §6: Java only
    ("POST", "/ai/product-import/extract"): "product_import",
    ("GET", "/ai/calculators/rules"): "legal_read",
    ("GET", "/ai/calculators/rules/{rule_id}"): "legal_read",
    ("POST", "/ai/calculators/rules"): "legal_write",
    ("POST", "/ai/calculators/rules/{rule_id}/confirm"): "legal_write",
    ("POST", "/ai/calculators/rules/{rule_id}/retire"): "legal_write",
    ("POST", "/ai/calculators/rules/{rule_id}/flag"): "legal_write",
}


def policy_groups(dependant) -> set[str]:
    groups = set()
    for dependency in dependant.dependencies:
        group = getattr(dependency.call, "policy_group", None)
        if group:
            groups.add(group)
        groups |= policy_groups(dependency)
    return groups


def ai_routes() -> list[tuple[str, Any]]:
    """(method, route) pairs; FastAPI >= 0.141 keeps included routers lazy, so flatten their effective contexts."""
    routes: list[Any] = []
    for entry in app.routes:
        if isinstance(entry, APIRoute):
            routes.append(entry)
        elif hasattr(entry, "effective_route_contexts"):
            routes.extend(entry.effective_route_contexts())
    return [(method, route) for route in routes if route.path.startswith("/ai") for method in route.methods]

def test_every_ai_route_has_exactly_its_spec_policy():
    actual = {}
    for method, route in ai_routes():
        groups = policy_groups(route.dependant)
        assert len(groups) == 1, f"{method} {route.path}: {groups}"
        actual[(method, route.path)] = groups.pop()
    assert actual == EXPECTED


@pytest.mark.parametrize(("method", "path"), sorted(EXPECTED))
async def test_every_ai_route_requires_a_token(method, path):
    concrete = re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        response = await client.request(method, concrete)
    assert response.status_code == 401, (method, path, response.text)
    assert response.json()["code"] == "missing_token"