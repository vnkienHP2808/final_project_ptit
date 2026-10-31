"""Loopback-only test UI gateway. Mock is in memory; live forwarding is opt-in and never retries."""

import asyncio
import os
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.entrypoints.schemas import ChatFeedbackRequest, ChatRequest, ChatResponse

SCENARIOS = {"answered", "clarification", "out_of_scope", "insufficient", "expert", "error", "slow", "unauthorized"}
QUOTE = "Đoạn văn mẫu dùng để kiểm tra việc mở và hiển thị trích dẫn trên giao diện."
REPLY = (
    "Giao diện đã nhận phản hồi mẫu và có thể mở nguồn trích dẫn [C1].\n\n"
    "Đây là kịch bản mô phỏng, không phải kết luận thuế."
)
DIST = Path(__file__).resolve().parents[1] / "test_ui/dist"


def create_app(*, allow_live: bool = False, upstream: str = "http://127.0.0.1:8000") -> FastAPI:
    target = urlparse(upstream)
    if target.scheme != "http" or target.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("The test UI upstream must be loopback HTTP")
    if target.username or target.password or target.path not in {"", "/"} or target.query or target.fragment:
        raise ValueError("Upstream must contain only a loopback origin")
    app = FastAPI(title="AI Test UI Gateway", docs_url=None, redoc_url=None, openapi_url=None)
    sessions: dict[str, dict] = {}

    @app.middleware("http")
    async def loopback_only(request: Request, call_next):
        # Defense in depth in addition to binding uvicorn to loopback. No CORS wildcard or public proxy.
        if request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            return JSONResponse({"detail": "Local test UI only"}, status_code=403)
        origin = request.headers.get("origin")
        allowed = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5174, 8010)}
        if origin and origin not in allowed:
            return JSONResponse({"detail": "Origin not allowed"}, status_code=403)
        return await call_next(request)

    @app.get("/dev-api/config")
    async def config():
        return {"live_enabled": allow_live, "mock_storage": "memory", "scenarios": sorted(SCENARIOS)}

    @app.post("/dev-api/mock/ai/chat", response_model=ChatResponse)
    async def mock_chat(body: ChatRequest, scenario: str = "answered"):
        if scenario not in SCENARIOS:
            raise HTTPException(422, "Unknown scenario")
        if scenario == "unauthorized":
            raise HTTPException(401, "Kịch bản token hết hạn (giả lập)")
        session = sessions.setdefault(
            body.session_id, {"title": body.question[:65], "messages": [], "status": "active"}
        )
        await asyncio.sleep(2.5 if scenario == "slow" else 0.25)
        followup = any(m["role"] == "assistant" for m in session["messages"])
        status, answer, clarification, code = "answered", REPLY, None, None
        if scenario == "clarification" and not followup:
            status, answer = "needs_clarification", ""
            clarification = "Anh/chị sử dụng xe cho mục đích nào?"
        elif scenario == "clarification":
            answer = "Đã nhận dữ kiện bổ sung của anh/chị. Luồng hỏi tiếp hoạt động [C1].\n\nĐây là phản hồi mô phỏng."
        elif scenario == "out_of_scope":
            status, answer = "out_of_scope", "Câu hỏi nằm ngoài phạm vi thuế và kế toán của trợ lý."
        elif scenario == "insufficient":
            status, answer = "insufficient_evidence", "Chưa có đủ căn cứ trong các nguồn để đưa ra kết luận."
        elif scenario == "error":
            status, answer, code = (
                "error",
                "Chưa thể hoàn tất câu trả lời. Anh/chị có thể kiểm tra lại kết nối.",
                "deadline_exceeded",
            )
        citations = [
            {
                "chunk_id": "demo-clause",
                "document_number": "TÀI LIỆU MÔ PHỎNG",
                "structure_path": "Mục 1 · Kiểm tra trích dẫn",
                "quote": QUOTE,
                "label": "C1",
            }
        ]
        result = ChatResponse(
            session_id=body.session_id,
            message_id=str(uuid4()),
            answer=answer,
            status=status,
            citations=citations if status == "answered" else [],
            clarification=clarification,
            confidence=0.8 if status == "answered" else 0.2,
            needs_expert=scenario == "expert",
            caveats=["Nguồn mẫu chỉ phục vụ kiểm tra giao diện."] if status == "answered" else [],
            error_code=code,
            intent="out_of_scope" if scenario == "out_of_scope" else "tax_question",
            trace_id=f"mock-{uuid4()}",
            citation_check={"mode": "mock", "paid_calls": 0},
        ).model_dump()
        now = datetime.now(UTC).isoformat()
        session["messages"].extend(
            [
                {
                    "message_id": str(uuid4()),
                    "role": "user",
                    "content": body.question,
                    "created_at": now,
                    "citations": [],
                },
                {
                    "message_id": result["message_id"],
                    "role": "assistant",
                    "content": answer or clarification,
                    "created_at": now,
                    "citations": result["citations"],
                    "response": result,
                    "is_correct": None,
                    "needs_expert": result["needs_expert"],
                },
            ]
        )
        if result["needs_expert"]:
            session["status"] = "pending_expert"
        return result

    @app.get("/dev-api/mock/ai/chat/{session_id}")
    async def mock_history(session_id: str):
        if session_id not in sessions:
            raise HTTPException(404, "Không tìm thấy phiên; bộ nhớ được làm mới khi gateway khởi động lại.")
        return {"session_id": session_id, **sessions[session_id]}

    @app.post("/dev-api/mock/ai/chat/{session_id}/messages/{message_id}/feedback")
    async def mock_feedback(session_id: str, message_id: UUID, body: ChatFeedbackRequest):
        session = sessions.get(session_id)
        message = next(
            (
                m
                for m in (session or {}).get("messages", [])
                if m["message_id"] == str(message_id) and m["role"] == "assistant"
            ),
            None,
        )
        if message is None:
            raise HTTPException(404, "Không tìm thấy câu trả lời trong phiên này")
        message.update(is_correct=body.is_correct, feedback_note=body.note)
        if not body.is_correct:
            session["status"] = "pending_expert"
            message["needs_expert"] = True
        return {
            "session_id": session_id,
            "message_id": str(message_id),
            "is_correct": body.is_correct,
            "status": session["status"],
        }

    async def forward(method: str, path: str, body=None):
        if not allow_live:
            raise HTTPException(403, "API model thật đang tắt. Chế độ thử không gọi provider trả phí.")
        # Secrets are loaded only on an explicitly enabled live request, never sent to the browser.
        from app.auth import create_internal_token
        from app.config import get_settings

        token = create_internal_token(get_settings(), user_id="ai-test-ui")
        try:
            async with httpx.AsyncClient(timeout=100, follow_redirects=False, trust_env=False) as client:
                response = await client.request(
                    method, upstream.rstrip("/") + path, json=body, headers={"Authorization": f"Bearer {token}"}
                )
        except httpx.TimeoutException as exc:
            raise HTTPException(
                504, "Ngừng chờ backend; request có thể vẫn đang được xử lý. Không tự gửi lại."
            ) from exc
        except httpx.RequestError as exc:
            raise HTTPException(502, "Không kết nối được AI Service tại localhost.") from exc
        if response.is_redirect:
            raise HTTPException(502, "AI Service trả chuyển hướng ngoài hợp đồng")
        try:
            data = response.json()
        except ValueError as exc:
            raise HTTPException(502, "AI Service không trả JSON hợp lệ") from exc
        return JSONResponse(data, status_code=response.status_code)

    def check_live_session(session_id: str):
        try:
            if not session_id.startswith("ui-test-") or str(UUID(session_id[8:])) != session_id[8:]:
                raise ValueError
        except ValueError as exc:
            raise HTTPException(422, "Dùng phiên ui-test-UUID riêng cho giao diện thử") from exc

    @app.post("/dev-api/live/ai/chat")
    async def live_chat(body: ChatRequest):
        check_live_session(body.session_id)
        return await forward("POST", "/ai/chat", body.model_dump(mode="json"))

    @app.get("/dev-api/live/ai/chat/products")
    async def live_products():
        return await forward("GET", "/ai/chat/products")

    @app.get("/dev-api/live/ai/chat/{session_id}")
    async def live_history(session_id: str):
        check_live_session(session_id)
        return await forward("GET", f"/ai/chat/{session_id}")

    @app.post("/dev-api/live/ai/chat/{session_id}/messages/{message_id}/feedback")
    async def live_feedback(session_id: str, message_id: UUID, body: ChatFeedbackRequest):
        check_live_session(session_id)
        return await forward("POST", f"/ai/chat/{session_id}/messages/{message_id}/feedback", body.model_dump())

    @app.api_route("/dev-api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
    async def unknown_api(path: str):
        raise HTTPException(404, "Route không có trong gateway thử nghiệm")

    if DIST.is_dir():
        app.mount("/", StaticFiles(directory=DIST, html=True), name="test-ui")
    return app


app = create_app(
    allow_live=os.environ.get("AI_TEST_UI_ALLOW_LIVE") == "1",
    upstream=os.environ.get("AI_TEST_UI_UPSTREAM", "http://127.0.0.1:8000"),
)
