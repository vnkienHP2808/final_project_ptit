"""Every error body carries a machine-readable `code` next to `detail` (spec section 5)."""

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.entrypoints.errors import install_error_handlers, status_for
from app.entrypoints.legacy_chat import _http_errors
from app.shared.errors import AccessDenied, Conflict, InvalidInput, NotFound, ServiceUnavailable, Unauthorized


class Body(BaseModel):
    n: int


def make_app(exc: Exception | None = None) -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/boom")
    async def boom():
        raise exc

    @app.post("/body")
    async def body(payload: Body):
        return payload

    return app


async def call(app: FastAPI, method: str, path: str, **kwargs) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.request(method, path, **kwargs)


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (Unauthorized("no"), 401, "invalid_token"),
        (Unauthorized("no", code="token_expired"), 401, "token_expired"),
        (AccessDenied("no"), 403, "forbidden"),
        (AccessDenied("no", code="not_session_owner"), 403, "not_session_owner"),
        (NotFound("no"), 404, "not_found"),
        (Conflict("no", code="session_busy"), 409, "session_busy"),
        (InvalidInput("no"), 422, "invalid_input"),
        (ServiceUnavailable("no"), 503, "not_ready"),
    ],
)
async def test_application_errors_have_code_and_detail(exc, status, code):
    response = await call(make_app(exc), "GET", "/boom")
    assert response.status_code == status
    assert response.json() == {"code": code, "detail": "no"}


async def test_http_exception_and_validation_errors_have_code():
    response = await call(make_app(HTTPException(404, "missing")), "GET", "/boom")
    assert response.json() == {"code": "not_found", "detail": "missing"}
    invalid = await call(make_app(), "POST", "/body", json={"n": "x"})
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "invalid_input" and isinstance(invalid.json()["detail"], list)


def test_status_for_uses_the_nearest_mapped_base_class():
    class SpecificConflict(Conflict):
        pass

    assert status_for(SpecificConflict("x")) == 409


async def test_legacy_wrapper_keeps_specific_code():
    @_http_errors
    async def fails(_self):
        raise Conflict("no", code="session_busy")

    app = FastAPI()
    install_error_handlers(app)

    @app.get("/legacy")
    async def legacy():
        await fails(None)

    response = await call(app, "GET", "/legacy")
    assert response.status_code == 409
    assert response.json() == {"code": "session_busy", "detail": "no"}
