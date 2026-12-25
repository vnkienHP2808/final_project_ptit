"""Expected application errors keep the existing HTTP error contract."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from app.auth import Principal, require_internal_jwt
from app.bootstrap import get_chat_service, get_idempotency_store
from app.entrypoints.errors import application_error_handler
from app.modules.tax_qa.api import router
from app.shared.errors import AccessDenied, ApplicationError, Conflict, InvalidInput, NotFound, ServiceUnavailable
from tests.conftest import FakeIdempotencyStore


@pytest.mark.parametrize(
    ("error_type", "status"),
    [
        (AccessDenied, 403),
        (NotFound, 404),
        (Conflict, 409),
        (InvalidInput, 422),
        (ServiceUnavailable, 503),
    ],
)
async def test_chat_route_maps_application_error_to_existing_http_response(error_type, status):
    app = FastAPI()
    app.add_exception_handler(ApplicationError, application_error_handler)
    app.include_router(router)
    app.dependency_overrides[require_internal_jwt] = lambda: Principal("7")
    app.dependency_overrides[get_idempotency_store] = lambda: FakeIdempotencyStore()
    app.dependency_overrides[get_chat_service] = lambda: SimpleNamespace(
        ask=AsyncMock(side_effect=error_type("Reason"))
    )
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/ai/chat", json={"session_id": "s", "question": "Question"}, headers={"Idempotency-Key": "k"}
        )
    assert response.status_code == status and response.json()["detail"] == "Reason"
    assert response.json()["code"] == error_type.default_code
