"""Anonymous public test gateway; model credentials and corpus stay on the RAG host."""

import asyncio
import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx
import jwt
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.entrypoints.schemas import ChatFeedbackRequest, ChatRequest

COOKIE = "__Host-chat_guest"
COOKIE_AGE = 7 * 86400


@dataclass(frozen=True)
class PublicSettings:
    origin: str
    internal_secret: str = field(repr=False)
    cookie_secret: str = field(repr=False)
    issuer: str = "spring-boot"
    upstream: str = "http://127.0.0.1:18000"
    daily_chats: int = 200
    chats_per_minute: int = 6
    concurrency: int = 2
    limits_db: str = "/var/lib/chatbot-test/limits.sqlite3"
    static_dir: str = "/opt/chatbot-test/test_ui/dist"

    def __post_init__(self):
        origin = urlsplit(self.origin)
        target = urlsplit(self.upstream)
        if origin.scheme != "https" or not origin.hostname or origin.path or origin.query or origin.fragment:
            raise ValueError("PUBLIC_ORIGIN must be a single HTTPS origin")
        if origin.username or origin.password:
            raise ValueError("Origin cannot contain credentials")
        if (
            target.scheme != "http"
            or target.hostname not in {"127.0.0.1", "localhost", "::1"}
            or target.username
            or target.password
            or target.path not in {"", "/"}
            or target.query
            or target.fragment
        ):
            raise ValueError("Upstream must be a loopback HTTP origin")
        if min(len(self.internal_secret), len(self.cookie_secret)) < 32:
            raise ValueError("Gateway secrets must have at least 32 characters")
        if self.internal_secret == self.cookie_secret:
            raise ValueError("Cookie and internal credentials must differ")
        if min(self.daily_chats, self.chats_per_minute, self.concurrency) < 1:
            raise ValueError("Public limits must be positive")


class BodyLimit:
    """Bound requests even when Content-Length is absent or dishonest."""

    def __init__(self, app, limit=32768):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            return await self.app(scope, receive, send)
        chunks, size = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > self.limit:
                return await JSONResponse({"detail": "Nội dung gửi lên quá lớn."}, status_code=413)(
                    scope, receive, send
                )
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        await self.app(scope, bounded_receive, send)


class ChatLimits:
    """Durable reservations count attempts, including upstream errors; no automatic retries."""

    def __init__(self, settings: PublicSettings):
        self.settings = settings
        Path(settings.limits_db).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(settings.limits_db) as db:
            db.execute("CREATE TABLE IF NOT EXISTS limits (bucket TEXT PRIMARY KEY, used INTEGER, expires INTEGER)")

    def reserve(self, ip: str):
        now = int(time.time())
        anonymous_ip = hmac.new(self.settings.cookie_secret.encode(), ip.encode(), hashlib.sha256).hexdigest()
        rules = [
            (f"day:{now // 86400}", self.settings.daily_chats, (now // 86400 + 1) * 86400),
            (f"ip:{anonymous_ip}:{now // 60}", self.settings.chats_per_minute, (now // 60 + 1) * 60),
        ]
        with sqlite3.connect(self.settings.limits_db, timeout=2) as db:
            db.execute("BEGIN IMMEDIATE")
            for bucket, maximum, expires in rules:
                row = db.execute("SELECT used FROM limits WHERE bucket=?", (bucket,)).fetchone()
                if row and row[0] >= maximum:
                    raise HTTPException(
                        429,
                        "Bản thử đã đạt giới hạn lượt hỏi. Vui lòng thử lại sau.",
                        headers={"Retry-After": str(max(1, expires - now))},
                    )
            db.execute("DELETE FROM limits WHERE expires <= ?", (now,))
            for bucket, _, expires in rules:
                db.execute(
                    "INSERT INTO limits VALUES (?,1,?) ON CONFLICT(bucket) DO UPDATE SET used=used+1",
                    (bucket, expires),
                )


def create_app(settings: PublicSettings, *, transport=None):
    app = FastAPI(title="Chatbot thử nghiệm", docs_url=None, redoc_url=None, openapi_url=None)
    limits, slots = ChatLimits(settings), asyncio.Semaphore(settings.concurrency)
    hostname = urlsplit(settings.origin).hostname
    app.add_middleware(BodyLimit)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[hostname, "127.0.0.1", "localhost"])

    def guest(request: Request) -> str:
        try:
            claims = jwt.decode(
                request.cookies.get(COOKIE, ""),
                settings.cookie_secret,
                algorithms=["HS256"],
                audience="chat-browser",
                issuer="chat-public",
                options={"require": ["sub", "exp", "iat", "aud", "iss"]},
            )
            subject = claims["sub"]
            if not isinstance(subject, str) or not subject.isascii() or not subject.isdigit():
                raise ValueError
            if not 0 < int(subject) < 2**63:
                raise ValueError
            return subject
        except (jwt.PyJWTError, ValueError) as exc:
            raise HTTPException(428, "Phiên trình duyệt đã hết hạn. Hãy tải lại trang rồi thử lại.") from exc

    @app.middleware("http")
    async def boundaries(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin != settings.origin:
            return JSONResponse({"detail": "Origin không được phép."}, status_code=403)
        if request.headers.get("sec-fetch-site") == "cross-site" and request.method != "GET":
            return JSONResponse({"detail": "Request khác website không được phép."}, status_code=403)
        result = await call_next(request)
        result.headers["Cache-Control"] = "no-store"
        result.headers["X-Content-Type-Options"] = "nosniff"
        result.headers["Referrer-Policy"] = "same-origin"
        return result

    @app.get("/dev-api/config")
    async def config(request: Request, response: Response):
        try:
            guest(request)
        except HTTPException:
            now = int(time.time())
            token = jwt.encode(
                {
                    "sub": str(secrets.randbelow(2**63 - 1) + 1),
                    "iat": now,
                    "exp": now + COOKIE_AGE,
                    "aud": "chat-browser",
                    "iss": "chat-public",
                },
                settings.cookie_secret,
                algorithm="HS256",
            )
            response.set_cookie(COOKIE, token, max_age=COOKIE_AGE, secure=True, httponly=True, samesite="lax", path="/")
        return {"live_enabled": True, "public_mode": True, "mock_storage": "disabled", "scenarios": []}

    @app.get("/healthz")
    async def health():
        try:
            async with httpx.AsyncClient(timeout=3, trust_env=False, transport=transport) as client:
                upstream = await client.get(settings.upstream + "/health")
                upstream.raise_for_status()
        except (httpx.HTTPError, ValueError):
            return JSONResponse({"status": "ai_disconnected"}, status_code=503)
        return {"status": "ok"}

    def check_session(session_id: str):
        try:
            if not session_id.startswith("ui-test-") or str(UUID(session_id[8:])) != session_id[8:]:
                raise ValueError
        except ValueError as exc:
            raise HTTPException(422, "Mã phiên thử không hợp lệ.") from exc

    def idempotency_key(request: Request) -> str:
        # The AI service requires a UUID Idempotency-Key from user principals.
        supplied = request.headers.get("idempotency-key", "")
        try:
            if str(UUID(supplied)) == supplied.lower():
                return supplied
        except ValueError:
            pass
        return str(uuid4())

    async def forward(request: Request, method: str, path: str, body=None, extra_headers=None):
        subject, now = guest(request), int(time.time())
        token = jwt.encode(
            # EC2 and the RAG host may differ slightly in wall-clock time. Backdate only
            # iat; the backend still verifies signature/issuer/subject and strict expiry.
            {"iss": settings.issuer, "sub": subject, "roles": [], "iat": now - 30, "exp": now + 120},
            settings.internal_secret,
            algorithm="HS256",
        )
        try:
            async with httpx.AsyncClient(
                timeout=95, trust_env=False, follow_redirects=False, transport=transport
            ) as client:
                result = await client.request(
                    method,
                    settings.upstream + path,
                    json=body,
                    headers={"Authorization": f"Bearer {token}", **(extra_headers or {})},
                )
        except httpx.TimeoutException as exc:
            raise HTTPException(504, "AI xử lý quá lâu. Kiểm tra lịch sử trước khi gửi lại.") from exc
        except httpx.RequestError as exc:
            raise HTTPException(503, "Máy chạy AI hiện chưa kết nối. Vui lòng thử lại sau.") from exc
        if result.is_redirect or result.status_code == 401:
            raise HTTPException(502, "Kết nối nội bộ AI gặp sự cố.")
        try:
            return JSONResponse(result.json(), status_code=result.status_code)
        except ValueError as exc:
            raise HTTPException(502, "AI không trả về dữ liệu hợp lệ.") from exc

    @app.post("/dev-api/live/ai/chat")
    async def chat(request: Request, body: ChatRequest):
        guest(request)
        check_session(body.session_id)
        if slots.locked():
            raise HTTPException(
                429, "AI đang xử lý đủ số lượt đồng thời. Vui lòng thử lại sau.", headers={"Retry-After": "5"}
            )
        async with slots:
            limits.reserve(request.client.host if request.client else "unknown")
            return await forward(
                request, "POST", "/ai/chat", body.model_dump(mode="json"), {"Idempotency-Key": idempotency_key(request)}
            )

    @app.get("/dev-api/live/ai/chat/products")
    async def products(request: Request):
        return await forward(request, "GET", "/ai/chat/products")

    @app.get("/dev-api/live/ai/chat/{session_id}")
    async def history(request: Request, session_id: str):
        check_session(session_id)
        return await forward(request, "GET", f"/ai/chat/{session_id}")

    @app.post("/dev-api/live/ai/chat/{session_id}/messages/{message_id}/feedback")
    async def feedback(request: Request, session_id: str, message_id: UUID, body: ChatFeedbackRequest):
        check_session(session_id)
        return await forward(
            request, "POST", f"/ai/chat/{session_id}/messages/{message_id}/feedback", body.model_dump(mode="json")
        )

    @app.api_route("/dev-api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def unknown(path: str):
        raise HTTPException(404, "Không có chức năng này trong bản thử.")

    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="test-ui")
    return app


def create_public_app():
    if os.environ.get("CHAT_PUBLIC_ENABLED") != "1":
        raise RuntimeError("Public chat must be explicitly enabled for deployment")
    return create_app(
        PublicSettings(
            origin=os.environ["PUBLIC_ORIGIN"],
            internal_secret=os.environ["INTERNAL_JWT_SECRET"],
            cookie_secret=os.environ["PUBLIC_COOKIE_SECRET"],
            issuer=os.environ.get("INTERNAL_JWT_ISSUER", "spring-boot"),
            upstream=os.environ.get("PUBLIC_AI_UPSTREAM", "http://127.0.0.1:18000"),
            daily_chats=int(os.environ.get("PUBLIC_DAILY_CHATS", "200")),
            chats_per_minute=int(os.environ.get("PUBLIC_CHATS_PER_MINUTE", "6")),
            concurrency=int(os.environ.get("PUBLIC_CHAT_CONCURRENCY", "2")),
        )
    )
