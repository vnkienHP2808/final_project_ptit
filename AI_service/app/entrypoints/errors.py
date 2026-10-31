"""Translate expected errors at the HTTP boundary into {"code", "detail"} bodies."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.shared.errors import (
    AccessDenied,
    ApplicationError,
    Conflict,
    InvalidInput,
    NotFound,
    ServiceUnavailable,
    Unauthorized,
)

STATUS_CODES = {
    Unauthorized: 401,
    AccessDenied: 403,
    NotFound: 404,
    Conflict: 409,
    InvalidInput: 422,
    ServiceUnavailable: 503,
}
HTTP_CODES = {
    400: "invalid_input",
    401: "invalid_token",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    422: "invalid_input",
    503: "not_ready",
}


class CodedHTTPException(HTTPException):
    """An HTTPException that keeps a specific machine code for the error body."""

    def __init__(self, status_code: int, detail: str, code: str) -> None:
        super().__init__(status_code, detail)
        self.code = code


def status_for(exc: ApplicationError) -> int:
    for cls in type(exc).__mro__:
        if cls in STATUS_CODES:
            return STATUS_CODES[cls]
    return 500


async def application_error_handler(request: Request, exc: ApplicationError) -> JSONResponse:
    body = {**jsonable_encoder(exc.extra), "code": exc.code, "detail": str(exc)}
    return JSONResponse(status_code=status_for(exc), content=body)


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": getattr(exc, "code", None) or HTTP_CODES.get(exc.status_code, "http_error"),
            "detail": exc.detail,
        },
        headers=getattr(exc, "headers", None),
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"code": "invalid_input", "detail": jsonable_encoder(exc.errors())})


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApplicationError, application_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
