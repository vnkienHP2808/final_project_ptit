# Plan triển khai: Hợp đồng tích hợp platform ↔ AI service

> **Cho agent thực thi:** BẮT BUỘC dùng skill superpowers:subagent-driven-development (khuyến nghị) hoặc superpowers:executing-plans để làm từng task. Mỗi bước có checkbox (`- [ ]`) để theo dõi.

**Mục tiêu:** AI service có phân quyền theo role cho mọi `/ai/**`. Quyền sở hữu chat chặt chẽ. Chat có idempotency và khóa phiên. Thêm API sidebar, hàng đợi duyệt và đối soát job. Callback có envelope mới và retry nền. Kèm compose overlay, OpenAPI và tài liệu bàn giao để nhóm platform tự ghép Java.

**Kiến trúc:**
- Giữ JWT nội bộ HS256 có sẵn (`app/auth.py`).
- Thêm dependency `require_policy("<nhóm>")` gắn vào từng route. Có test bảo đảm mỗi route có đúng một nhóm.
- Trạng thái mới (idempotency, khóa phiên, người tạo job, thời điểm cập nhật job) nằm trong một migration Alembic.
- Callback chạy nền trong worker, retry theo lịch cấu hình được. Không có outbox; polling `GET /ai/jobs` là lưới an toàn.

**Tech stack:** FastAPI, SQLAlchemy async + asyncpg, Alembic, PyJWT, httpx, Redis Streams (fakeredis trong test), pytest + pytest-asyncio.

**Spec:** `docs/specs/2026-10-28-platform-integration-design.md`. Người thực thi đọc cả spec lẫn plan.

## Global Constraints

- Chỉ sửa trong `AI_service`. Không sửa tay `../backend`, `../frontend`, `../db`.
- **Không tự tạo nhánh, không commit, không push.** Mỗi task kết thúc bằng bước "Checkpoint": ghi file vào danh sách bàn giao. Khi xong cả feature, đưa danh sách file và gợi ý commit để người dùng commit tay. Commit message không có `Co-Authored-By` và không có dòng "Generated with Claude Code".
- Không đưa `.env`, connection URL có mật khẩu, API key hoặc private key vào code, log, tài liệu hay commit.
- Test không gọi model trả phí. Mọi lần chạy có tốn tiền phải hỏi trước.
- Không chạy migration lên DB `ai` thật nếu chưa hỏi. Test migration chỉ chạy trên `ai_test`/`ai_migration_test`.
- Không chạy song song nhiều tiến trình pytest integration (fixture dọn bảng dùng chung).
- **Đánh số migration:** plan này làm trước kho luật nên dùng `0007_platform_integration.py`. Spec ghi `0008`, nhưng spec cho phép đổi số theo thứ tự thực tế. Spec kho luật sẽ dùng `0008`.
- Mã lỗi HTTP: body `{"code": "<mã>", "detail": "<mô tả>"}` (spec mục 5).
- Role mặc định đúng bảng spec 3.4:
  - `chat=*`
  - `chat_review=TAX_REVIEWER,OWNER`
  - `legal_read=*`
  - `legal_write=TAX_REVIEWER,OWNER`
  - `tax=ACCOUNTANT,OWNER`
  - `forecast=WAREHOUSE_STAFF,ACCOUNTANT,OWNER`
  - `jobs=*` (thấy tất cả: `OWNER`)
  - `admin_usage=OWNER`
- Hạn JWT callback 5 phút. `iss=ai-service`, `sub=ai-worker`, `aud=spring-boot`.
- Lệnh chạy test trên Windows: `.\.venv\Scripts\python.exe -m pytest ...`. Lint: `.\.venv\Scripts\python.exe -m ruff check .`.

**Hai chỗ plan làm cụ thể hơn spec:**
1. Bảng `chat_idempotency_keys` có thêm cột `response jsonb` để trả lại đúng response đã lưu. Spec chỉ ghi `message_id`, mà từ `message_id` không dựng lại được `trace_id` và `citation_check`.
2. Khóa phiên là cột `chat_sessions.locked_until`, dùng `UPDATE … WHERE locked_until IS NULL OR locked_until <= now`. Cách này nguyên tử và không cần Redis. Spec chỉ yêu cầu "khóa có thời hạn".

**Một chỗ spec tự mâu thuẫn, plan chốt như sau:** spec ghi "backoff 1, 2, 4, 8… giây, trần 5 phút, tổng khoảng 10 phút". Sáu lần nhân đôi từ 1 giây chỉ được khoảng 63 giây. Plan dùng lịch `CALLBACK_RETRY_DELAYS=[10,20,40,80,160,300]`: 6 lần retry, trần 300 giây, tổng 610 giây ≈ 10 phút.

## Review Focus

1. **Claim `roles` là chuỗi thay vì mảng** (`"roles": "ACCOUNTANT"`). Nếu để nguyên, `tuple("ACCOUNTANT")` thành các ký tự. Kỳ vọng: 401 `invalid_token`. Test ở Task 2.
2. **Bấm gửi hai lần vào cùng phiên với hai key khác nhau.** Câu thứ hai phải nhận 409 `session_busy`. Khóa phải được nhả khi pipeline lỗi, và tự hết hạn nếu tiến trình chết. Test ở Task 6.
3. **Gửi lại cùng `Idempotency-Key` sau một lần bị exception** (ví dụ ERP lỗi 503). Kỳ vọng: được chạy lại, không kẹt 409 suốt 24 giờ. Test ở Task 7.
4. **`GET /ai/chat/sessions` và `/ai/chat/review-queue` bị route `/{session_id}` nuốt mất**, trả 404 "Chat session not found". Kỳ vọng: route cố định khai báo trước. Test ở Task 8.
5. **Retry callback kéo dài khoảng 10 phút trong khi JWT callback chỉ sống 5 phút.** Kỳ vọng: mỗi lần thử ký token mới. Test ở Task 10.

Lưu ý thêm, không có test tự động (ghi vào tài liệu bàn giao, Task 12): ngoài development, `ALLOW_SERVICE_PRINCIPALS=false`. Vì vậy job đối soát phía Java phải ký JWT bằng `sub` của một tài khoản `OWNER` (thấy mọi job) hoặc của chính người tạo job. Không dùng `sub` dạng chữ.

## Bản đồ file

| File | Trách nhiệm |
|---|---|
| `app/shared/errors.py` | `ApplicationError.code`, thêm `Unauthorized` |
| `app/entrypoints/errors.py` | Body lỗi `{"code","detail"}` cho mọi loại lỗi; `install_error_handlers` |
| `app/entrypoints/legacy_chat.py` | Dùng `status_for` |
| `app/config.py`, `.env.example` | `AI_ROLE_POLICY`, `ALLOW_SERVICE_PRINCIPALS`, `CALLBACK_JWT_SECRET`, `CALLBACK_RETRY_DELAYS`, TTL idempotency, biên khóa phiên |
| `app/auth.py` | Phân loại chủ thể, `require_policy`, `allowed`, lỗi có mã |
| `app/main.py` | Gắn handler lỗi |
| `app/modules/*/api.py`, `app/entrypoints/{jobs,admin}.py` | Gắn policy; endpoint mới |
| `app/infrastructure/persistence/models.py`, `migrations/versions/0007_platform_integration.py` | `ai_jobs.created_by/updated_at`, `chat_sessions.locked_until`, bảng `chat_idempotency_keys` |
| `app/modules/tax_qa/domain/chat.py` | `check_owner` theo spec 3.3 |
| `app/modules/tax_qa/application/{service,ports,idempotency}.py` | Khóa phiên, danh sách phiên, hàng đợi duyệt, idempotency |
| `app/infrastructure/persistence/{chat_repository,idempotency_store}.py` | Truy vấn SQL tương ứng |
| `app/bootstrap.py` | `get_idempotency_store`, truyền thời gian khóa |
| `app/entrypoints/schemas.py` | DTO mới; `ExpertReviewRequest` bỏ `reviewer_id` |
| `app/shared/ports.py`, `app/infrastructure/messaging/{jobs,job_queue}.py`, `app/modules/ingestion/{ports,service}.py`, `app/infrastructure/persistence/document_registry.py` | `created_by`, `list_jobs` |
| `app/workers/{callbacks,consumer}.py` | Envelope, retry nền, `CALLBACK_FAILED` |
| `deploy/docker-compose.platform.yml` | Compose overlay |
| `scripts/export_openapi.py`, `docs/integration/openapi.json` | Contract |
| `docs/integration/PLATFORM_INTEGRATION.md` | Tài liệu bàn giao |
| `scripts/simulate_platform.py` | Giả lập Java với service đang chạy, chỉ endpoint miễn phí |
| `tests/...` | Xem từng task |

---

### Task 1: Mã lỗi máy đọc trong mọi body lỗi

**Files:**
- Modify: `app/shared/errors.py:1-25`
- Modify: `app/entrypoints/errors.py` (toàn file)
- Modify: `app/entrypoints/legacy_chat.py:10,23`
- Modify: `app/main.py:7,18`
- Modify: `tests/unit/test_application_http_errors.py:37`
- Create: `tests/unit/test_error_codes.py`

**Interfaces:**
- Produces: `ApplicationError(message: str = "", *, code: str | None = None)` với thuộc tính `.code`. `Unauthorized(ApplicationError)` → 401. `status_for(exc: ApplicationError) -> int`. `install_error_handlers(app: FastAPI) -> None`.

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_error_codes.py`:

```python
"""Every error body carries a machine-readable `code` next to `detail` (spec section 5)."""

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.entrypoints.errors import install_error_handlers, status_for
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
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_error_codes.py -q`
Expected: FAIL, `ImportError: cannot import name 'Unauthorized'`

- [ ] **Step 3: Cài đặt**

`app/shared/errors.py`: thay khối từ `class ApplicationError` tới hết `class ServiceUnavailable` bằng:

```python
class ApplicationError(Exception):
    """An expected failure that an entrypoint can translate for its transport."""

    default_code = "application_error"

    def __init__(self, message: str = "", *, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code or self.default_code


class Unauthorized(ApplicationError):
    default_code = "invalid_token"


class NotFound(ApplicationError):
    default_code = "not_found"


class AccessDenied(ApplicationError):
    default_code = "forbidden"


class Conflict(ApplicationError):
    default_code = "conflict"


class InvalidInput(ApplicationError):
    default_code = "invalid_input"


class ServiceUnavailable(ApplicationError):
    default_code = "not_ready"
```

`app/entrypoints/errors.py` (thay toàn file):

```python
"""Translate expected errors at the HTTP boundary into {"code", "detail"} bodies."""

from fastapi import FastAPI, Request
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


def status_for(exc: ApplicationError) -> int:
    for cls in type(exc).__mro__:
        if cls in STATUS_CODES:
            return STATUS_CODES[cls]
    return 500


async def application_error_handler(request: Request, exc: ApplicationError) -> JSONResponse:
    return JSONResponse(status_code=status_for(exc), content={"code": exc.code, "detail": str(exc)})


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": HTTP_CODES.get(exc.status_code, "http_error"), "detail": exc.detail},
        headers=getattr(exc, "headers", None),
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"code": "invalid_input", "detail": jsonable_encoder(exc.errors())})


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApplicationError, application_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
```

`app/entrypoints/legacy_chat.py`: dòng 10 đổi thành `from app.entrypoints.errors import status_for`. Dòng 23 đổi thành `raise HTTPException(status_for(exc), str(exc)) from exc`.

`app/main.py`:
- Dòng 7 đổi thành `from app.entrypoints.errors import install_error_handlers`.
- Dòng 18 đổi thành `install_error_handlers(app)`.
- Xóa import `ApplicationError` ở dòng 13 nếu không còn dùng.

`tests/unit/test_application_http_errors.py`:
- Dòng 37 đổi thành `assert response.status_code == status and response.json()["detail"] == "Reason"`.
- Thêm dòng `assert response.json()["code"] == error_type.default_code`.

- [ ] **Step 4: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_error_codes.py tests/unit/test_application_http_errors.py -q`
Expected: PASS

- [ ] **Step 5: Checkpoint.** Không commit. Ghi 6 file trên vào danh sách bàn giao.

---

### Task 2: Phân loại chủ thể và `require_policy`

**Files:**
- Modify: `app/config.py:14-18` (thêm cấu hình) và `validate_settings`
- Modify: `app/auth.py` (toàn file)
- Modify: `tests/unit/test_auth.py` (đổi `HTTPException` → `Unauthorized`)
- Create: `tests/unit/test_auth_policy.py`

**Interfaces:**
- Consumes: `Unauthorized`, `AccessDenied` (Task 1).
- Produces:
  - `Principal.is_user -> bool`
  - `DEFAULT_ROLE_POLICY: dict[str, tuple[str, ...]]`
  - `policy_roles(settings, group) -> tuple[str, ...]`
  - `allowed(principal, group, settings) -> bool`
  - `require_policy(group: str)`: dependency trả `Principal`, có thuộc tính `.policy_group`
  - `require_internal_jwt` giữ nguyên tên, giờ chặn tài khoản dịch vụ khi không được phép
  - `service_principals_allowed(settings) -> bool` trong `app/config.py`
  - Settings mới:
    - `ai_role_policy: dict[str, list[str]]`
    - `allow_service_principals: bool | None`
    - `callback_jwt_secret: str | None`
    - `callback_retry_delays: list[float]`
    - `chat_idempotency_ttl_hours: int`
    - `chat_session_lock_margin_seconds: float`

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_auth_policy.py`:

```python
"""Principal kinds and the role policy (spec 3.2 and 3.4)."""

import time

import httpx
import jwt
import pytest
from fastapi import Depends, FastAPI

from app.auth import Principal, allowed, create_internal_token, decode_internal_token, require_policy
from app.config import Settings, get_settings
from app.entrypoints.errors import install_error_handlers
from app.shared.errors import Unauthorized

SECRET = "unit-secret-0123456789abcdef0123456789"


def make_settings(**overrides) -> Settings:
    return Settings(_env_file=None, internal_jwt_secret=SECRET, **overrides)


def user(*roles: str, sub: str = "5") -> Principal:
    return Principal(user_id=sub, roles=roles)


@pytest.mark.parametrize(
    ("principal", "group", "expected"),
    [
        (user("ACCOUNTANT"), "forecast", True),
        (user("WAREHOUSE_STAFF"), "forecast", True),
        (user("SALES_STAFF"), "forecast", False),
        (user("ACCOUNTANT"), "tax", True),
        (user("HR_STAFF"), "tax", False),
        (user("OWNER"), "admin_usage", True),
        (user("ADMIN"), "admin_usage", False),
        (user("ACCOUNTANT"), "admin_usage", False),
        (user("TAX_REVIEWER"), "legal_write", True),
        (user("ACCOUNTANT"), "legal_write", False),
        (user("ADMIN"), "legal_read", True),
        (user(), "chat", True),
        (user("TAX_REVIEWER"), "chat_review", True),
        (user("ACCOUNTANT"), "chat_review", False),
        (user("OWNER"), "jobs_all", True),
        (user("ACCOUNTANT"), "jobs_all", False),
        (Principal("ai-test-ui", ("OWNER",)), "legal_write", False),
        (Principal("ai-test-ui", ("OWNER",)), "chat_review", False),
        (Principal("ai-test-ui"), "chat", True),
    ],
)
def test_default_role_matrix(principal, group, expected):
    assert allowed(principal, group, make_settings()) is expected


def test_role_policy_override_replaces_only_named_groups():
    settings = make_settings(ai_role_policy={"forecast": ["OWNER"]})
    assert allowed(user("ACCOUNTANT"), "forecast", settings) is False
    assert allowed(user("ACCOUNTANT"), "tax", settings) is True


def test_unknown_policy_group_fails_at_definition_time():
    with pytest.raises(ValueError):
        require_policy("chats")


def test_roles_claim_must_be_a_list_of_strings():
    settings = make_settings()
    now = int(time.time())
    token = jwt.encode(
        {"iss": "spring-boot", "sub": "5", "roles": "ACCOUNTANT", "iat": now, "exp": now + 60},
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(Unauthorized) as exc:
        decode_internal_token(token, settings)
    assert exc.value.code == "invalid_token"


def policy_app(settings: Settings) -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)
    app.dependency_overrides[get_settings] = lambda: settings

    @app.get("/review", dependencies=[Depends(require_policy("chat_review"))])
    async def review():
        return {"ok": True}

    @app.get("/chat", dependencies=[Depends(require_policy("chat"))])
    async def chat():
        return {"ok": True}

    return app


async def get(app: FastAPI, path: str, token: str | None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.get(path, headers=headers)


async def test_http_codes_for_missing_token_wrong_role_and_service_principal():
    settings = make_settings(app_env="development")
    app = policy_app(settings)
    missing = await get(app, "/chat", None)
    assert missing.status_code == 401 and missing.json()["code"] == "missing_token"
    wrong_role = await get(app, "/review", create_internal_token(settings, "5", ["ACCOUNTANT"]))
    assert wrong_role.status_code == 403 and wrong_role.json()["code"] == "role_forbidden"
    service = await get(app, "/review", create_internal_token(settings, "ai-test-ui", ["OWNER"]))
    assert service.status_code == 403 and service.json()["code"] == "service_principal_forbidden"
    assert (await get(app, "/chat", create_internal_token(settings, "ai-test-ui"))).status_code == 200


async def test_service_principals_are_rejected_outside_development_by_default():
    settings = make_settings(app_env="production")
    response = await get(policy_app(settings), "/chat", create_internal_token(settings, "ai-test-ui"))
    assert response.status_code == 403 and response.json()["code"] == "service_principal_forbidden"
    allowed_app = policy_app(make_settings(app_env="production", allow_service_principals=True))
    assert (await get(allowed_app, "/chat", create_internal_token(settings, "ai-test-ui"))).status_code == 200


async def test_expired_token_has_token_expired_code():
    settings = make_settings()
    now = int(time.time())
    token = jwt.encode({"iss": "spring-boot", "sub": "5", "iat": now - 120, "exp": now - 60}, SECRET, algorithm="HS256")
    response = await get(policy_app(settings), "/chat", token)
    assert response.status_code == 401 and response.json()["code"] == "token_expired"
```

Sửa `tests/unit/test_auth.py`:
- Thay `from fastapi import HTTPException` bằng `from app.shared.errors import Unauthorized`.
- Ba chỗ `pytest.raises(HTTPException)` đổi thành `pytest.raises(Unauthorized)`.
- Dòng 50–51 đổi thành `assert exc.value.code == "token_expired"`.
- Dòng 59 đổi thành `assert exc.value.code == "invalid_token"`.

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_auth_policy.py tests/unit/test_auth.py -q`
Expected: FAIL, `ImportError: cannot import name 'allowed'`

- [ ] **Step 3: Cài đặt cấu hình**

`app/config.py`: thêm ngay sau dòng `callback_jwt_audience: str = "spring-boot"`:

```python
    callback_jwt_secret: str | None = Field(default=None, repr=False)  # falls back to INTERNAL_JWT_SECRET
    callback_retry_delays: list[float] = Field(default_factory=lambda: [10, 20, 40, 80, 160, 300])
    # Group -> Java role codes; only the named groups override app.auth.DEFAULT_ROLE_POLICY.
    ai_role_policy: dict[str, list[str]] = Field(default_factory=dict)
    allow_service_principals: bool | None = None  # None: only in development environments
    chat_idempotency_ttl_hours: int = Field(default=24, ge=1)
    chat_session_lock_margin_seconds: float = Field(default=15.0, ge=0)
```

Thay hàm `validate_settings` và thêm `service_principals_allowed` ngay dưới nó:

```python
def validate_settings(settings: Settings) -> None:
    """Refuse to start outside development with a guessable internal or callback JWT secret."""
    if settings.app_env.lower() in DEV_ENVIRONMENTS:
        return
    secret = settings.internal_jwt_secret
    if secret == DEFAULT_JWT_SECRET or len(secret.encode()) < 32:
        raise ValueError("INTERNAL_JWT_SECRET must be set to a random value of at least 32 bytes")
    if settings.callback_jwt_secret and len(settings.callback_jwt_secret.encode()) < 32:
        raise ValueError("CALLBACK_JWT_SECRET must be at least 32 bytes when set")


def service_principals_allowed(settings: Settings) -> bool:
    if settings.allow_service_principals is not None:
        return settings.allow_service_principals
    return settings.app_env.lower() in DEV_ENVIRONMENTS
```

- [ ] **Step 4: Cài đặt `app/auth.py`** (thay toàn file)

```python
"""Internal JWT between Spring Boot and the AI Service (HS256, shared secret) and the role policy."""

import time
from dataclasses import dataclass, field

import jwt
from fastapi import Depends, Request

from app.config import Settings, get_settings, service_principals_allowed
from app.shared.errors import AccessDenied, Unauthorized

# Spec 3.4. "*" means any authenticated principal; jobs_all is checked inside the jobs routes.
DEFAULT_ROLE_POLICY: dict[str, tuple[str, ...]] = {
    "chat": ("*",),
    "chat_review": ("TAX_REVIEWER", "OWNER"),
    "legal_read": ("*",),
    "legal_write": ("TAX_REVIEWER", "OWNER"),
    "tax": ("ACCOUNTANT", "OWNER"),
    "forecast": ("WAREHOUSE_STAFF", "ACCOUNTANT", "OWNER"),
    "jobs": ("*",),
    "jobs_all": ("OWNER",),
    "admin_usage": ("OWNER",),
}
USER_ONLY_GROUPS = frozenset({"chat_review", "legal_write"})


@dataclass(frozen=True)
class Principal:
    user_id: str
    roles: tuple[str, ...] = field(default_factory=tuple)

    @property
    def user_ref(self) -> int | None:
        """Spring Boot's users.id (BIGINT) when `sub` is numeric; None for service tokens such as "ai-service"."""
        return int(self.user_id) if self.user_id.isascii() and self.user_id.isdigit() else None

    @property
    def is_user(self) -> bool:
        return self.user_ref is not None


def create_internal_token(settings: Settings, user_id: str = "ai-service", roles: list[str] | None = None) -> str:
    now = int(time.time())
    payload = {
        "iss": settings.internal_jwt_issuer,
        "sub": user_id,
        "roles": roles or [],
        "iat": now,
        "exp": now + settings.internal_jwt_ttl_seconds,
    }
    return jwt.encode(payload, settings.internal_jwt_secret, algorithm="HS256")


def decode_internal_token(token: str, settings: Settings) -> Principal:
    try:
        claims = jwt.decode(
            token,
            settings.internal_jwt_secret,
            algorithms=["HS256"],
            issuer=settings.internal_jwt_issuer,
            options={"require": ["exp", "iss", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise Unauthorized("token expired", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise Unauthorized("invalid token", code="invalid_token") from exc
    roles = claims.get("roles") or []
    if not isinstance(roles, list) or not all(isinstance(role, str) for role in roles):
        raise Unauthorized("roles claim must be a list of role codes", code="invalid_token")
    return Principal(user_id=str(claims["sub"]), roles=tuple(roles))


async def require_internal_jwt(request: Request, settings: Settings = Depends(get_settings)) -> Principal:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Unauthorized("missing bearer token", code="missing_token")
    principal = decode_internal_token(token, settings)
    if not principal.is_user and not service_principals_allowed(settings):
        raise AccessDenied("Service principals are disabled", code="service_principal_forbidden")
    return principal


def policy_roles(settings: Settings, group: str) -> tuple[str, ...]:
    return tuple(settings.ai_role_policy.get(group, DEFAULT_ROLE_POLICY[group]))


def allowed(principal: Principal, group: str, settings: Settings) -> bool:
    if group in USER_ONLY_GROUPS and not principal.is_user:
        return False
    roles = policy_roles(settings, group)
    return "*" in roles or bool(set(roles) & set(principal.roles))


def require_policy(group: str):
    if group not in DEFAULT_ROLE_POLICY:
        raise ValueError(f"Unknown policy group: {group}")

    async def dependency(
        principal: Principal = Depends(require_internal_jwt), settings: Settings = Depends(get_settings)
    ) -> Principal:
        if group in USER_ONLY_GROUPS and not principal.is_user:
            raise AccessDenied("Service principals cannot perform this action", code="service_principal_forbidden")
        if not allowed(principal, group, settings):
            raise AccessDenied(f"Role not allowed for {group}", code="role_forbidden")
        return principal

    dependency.policy_group = group  # read by the route-policy test
    return dependency
```

- [ ] **Step 5: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_auth_policy.py tests/unit/test_auth.py tests/unit/test_error_codes.py -q`
Expected: PASS

- [ ] **Step 6: Checkpoint.** Không commit. Ghi `app/config.py`, `app/auth.py` và 2 file test vào danh sách bàn giao.

---

### Task 3: Gắn policy cho mọi route `/ai/**`

**Files:**
- Modify: `app/modules/tax_alert/api.py:8`, `app/modules/forecasting/api.py:7`, `app/entrypoints/admin.py:10`, `app/entrypoints/jobs.py:9` (policy ở mức router)
- Modify: `app/modules/ingestion/api.py` (policy theo route)
- Modify: `app/modules/tax_qa/api.py` (policy theo route)
- Modify: `tests/integration/test_api_flow.py:71`, `tests/integration/test_jev_chat_api.py:98` (role `OWNER`)
- Create: `tests/unit/test_route_policies.py`

**Interfaces:**
- Consumes: `require_policy` (Task 2).
- Produces: bảng `EXPECTED` trong `tests/unit/test_route_policies.py`. Task 8 và Task 9 thêm dòng vào bảng này khi thêm route.

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_route_policies.py`:

```python
"""Every /ai route carries exactly one role policy, the one in spec 3.4, and refuses requests without a JWT."""

import re

import httpx
import pytest
from fastapi.routing import APIRoute

from app.main import app

EXPECTED = {
    ("POST", "/ai/chat"): "chat",
    ("GET", "/ai/chat/products"): "chat",
    ("GET", "/ai/chat/{session_id}"): "chat",
    ("POST", "/ai/chat/{session_id}/messages/{message_id}/feedback"): "chat",
    ("POST", "/ai/chat/{session_id}/expert-review"): "chat_review",
    ("POST", "/ai/documents"): "legal_write",
    ("POST", "/ai/documents/upload"): "legal_write",
    ("GET", "/ai/documents/{document_id}/status"): "legal_read",
    ("GET", "/ai/documents/{document_id}/validity"): "legal_read",
    ("POST", "/ai/tax/check"): "tax",
    ("POST", "/ai/tax/scan"): "tax",
    ("GET", "/ai/alerts"): "tax",
    ("POST", "/ai/alerts/{alert_id}/feedback"): "tax",
    ("POST", "/ai/forecast/run"): "forecast",
    ("GET", "/ai/forecast/{product_id}"): "forecast",
    ("GET", "/ai/suggestions/restock"): "forecast",
    ("GET", "/ai/suggestions/pricing"): "forecast",
    ("GET", "/ai/jobs/{job_id}"): "jobs",
    ("GET", "/ai/admin/usage"): "admin_usage",
}


def policy_groups(dependant) -> set[str]:
    groups = set()
    for dependency in dependant.dependencies:
        group = getattr(dependency.call, "policy_group", None)
        if group:
            groups.add(group)
        groups |= policy_groups(dependency)
    return groups


def ai_routes() -> list[tuple[str, APIRoute]]:
    return [
        (method, route)
        for route in app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/ai")
        for method in route.methods
    ]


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
    concrete = concrete.replace("/ai/forecast/00000000-0000-0000-0000-000000000000", "/ai/forecast/1")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        response = await client.request(method, concrete)
    assert response.status_code == 401, (method, path, response.text)
    assert response.json()["code"] == "missing_token"
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_route_policies.py -q`
Expected: FAIL, `AssertionError: POST /ai/chat: set()`

- [ ] **Step 3: Gắn policy mức router**

Ở mỗi file, thêm `from app.auth import require_policy` và sửa dòng khai báo `APIRouter(...)`. Nếu file chưa import `Depends` từ `fastapi` thì thêm vào.

- `app/modules/tax_alert/api.py`: `router = APIRouter(prefix="/ai", tags=["tax"], dependencies=[Depends(require_policy("tax"))])`
- `app/modules/forecasting/api.py`: `router = APIRouter(prefix="/ai", tags=["forecast"], dependencies=[Depends(require_policy("forecast"))])`
- `app/entrypoints/admin.py`: `router = APIRouter(prefix="/ai/admin", tags=["admin"], dependencies=[Depends(require_policy("admin_usage"))])`
- `app/entrypoints/jobs.py`: `router = APIRouter(prefix="/ai/jobs", tags=["jobs"], dependencies=[Depends(require_policy("jobs"))])`

- [ ] **Step 4: Gắn policy theo route**

`app/modules/ingestion/api.py`:
- Thêm `from app.auth import require_policy`.
- Thêm `dependencies=[Depends(require_policy("legal_write"))]` vào `@router.post("", ...)` và `@router.post("/upload", ...)`.
- Thêm `dependencies=[Depends(require_policy("legal_read"))]` vào hai `@router.get(...)`.

`app/modules/tax_qa/api.py`:
- Import đổi thành `from app.auth import Principal, require_internal_jwt, require_policy`.
- Định nghĩa ở đầu file: `CHAT = [Depends(require_policy("chat"))]` và `REVIEW = [Depends(require_policy("chat_review"))]`.
- Thêm `dependencies=CHAT` vào decorator của `create_chat`, `product_catalog`, `get_chat_history`, `record_feedback`.
- Thêm `dependencies=REVIEW` vào decorator của `expert_review`.

- [ ] **Step 5: Sửa role trong test integration hiện có**

Các endpoint ghi kho luật, duyệt và usage giờ cần role `TAX_REVIEWER`/`OWNER`:
- `tests/integration/test_api_flow.py:71`: `roles=["ACCOUNTANT"]` → `roles=["OWNER"]`
- `tests/integration/test_jev_chat_api.py:98`: `roles=["ACCOUNTANT"]` → `roles=["OWNER"]`

- [ ] **Step 6: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit -q`
Expected: PASS, không có test unit nào khác bị hỏng.

- [ ] **Step 7: Checkpoint.** Không commit. Ghi 6 file `api.py`/router và 3 file test vào danh sách bàn giao.

---

### Task 4: Migration 0007 và model

**Files:**
- Modify: `app/infrastructure/persistence/models.py` (`ChatSession`, `AIJob`, thêm `ChatIdempotencyKey` ngay sau `ChatMessage`)
- Create: `migrations/versions/0007_platform_integration.py`
- Test: `tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database` (đã có; so model với migration rồi downgrade về base)

**Interfaces:**
- Produces:
  - `ChatSession.locked_until: datetime | None`
  - `AIJob.created_by: int | None`
  - `AIJob.updated_at: datetime`
  - `ChatIdempotencyKey` với các trường `principal`, `key`, `request_hash`, `status`, `message_id`, `response`, `created_at`, `expires_at`

- [ ] **Step 1: Sửa model trước, rồi chạy test so khớp để thấy hỏng**

`ChatSession`: thêm sau dòng `updated_at`:

```python
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # one question at a time
```

`AIJob`:
- Trong `__table_args__`, thêm `Index("ix_ai_jobs_status_updated", "status", "updated_at"),` sau `Index("ix_ai_jobs_type_created", ...)`.
- Thêm cột sau `finished_at`:

```python
    created_by: Mapped[int | None] = mapped_column(BigInteger, index=True)  # users.id; NULL for service principals
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
```

Thêm class sau `ChatMessage`:

```python
class ChatIdempotencyKey(Base):
    """One POST /ai/chat submission per (principal, Idempotency-Key), kept for CHAT_IDEMPOTENCY_TTL_HOURS."""

    __tablename__ = "chat_idempotency_keys"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'done')", name="ck_chat_idempotency_keys_status"),
        Index("ix_chat_idempotency_keys_expires", "expires_at"),
    )

    principal: Mapped[str] = mapped_column(String(100), primary_key=True)  # JWT sub
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="running")
    message_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False))
    response: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
```

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database -q`
Expected: FAIL, `diff` khác rỗng (thiếu cột và bảng mới).

- [ ] **Step 2: Viết migration**

`migrations/versions/0007_platform_integration.py`:

```python
"""Platform integration: job ownership and update time, chat idempotency keys, chat session lock.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("ai_jobs", sa.Column("created_by", sa.BigInteger(), nullable=True))
    op.create_index("ix_ai_jobs_created_by", "ai_jobs", ["created_by"])
    op.add_column("ai_jobs", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE ai_jobs SET updated_at = coalesce(finished_at, started_at, created_at)")
    op.alter_column("ai_jobs", "updated_at", nullable=False)
    op.create_index("ix_ai_jobs_status_updated", "ai_jobs", ["status", "updated_at"])

    op.add_column("chat_sessions", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "chat_idempotency_keys",
        sa.Column("principal", sa.String(100), primary_key=True),
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("message_id", UUID(as_uuid=False), nullable=True),
        sa.Column("response", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('running', 'done')", name="ck_chat_idempotency_keys_status"),
    )
    op.create_index("ix_chat_idempotency_keys_expires", "chat_idempotency_keys", ["expires_at"])


def downgrade():
    op.drop_index("ix_chat_idempotency_keys_expires", table_name="chat_idempotency_keys")
    op.drop_table("chat_idempotency_keys")
    op.drop_column("chat_sessions", "locked_until")
    op.drop_index("ix_ai_jobs_status_updated", table_name="ai_jobs")
    op.drop_column("ai_jobs", "updated_at")
    op.drop_index("ix_ai_jobs_created_by", table_name="ai_jobs")
    op.drop_column("ai_jobs", "created_by")
```

- [ ] **Step 3: Chạy lại, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database tests/unit/test_models.py -q`
Expected: PASS. Migration upgrade → so khớp model → downgrade về base đều chạy trên `ai_migration_test`, không đụng DB `ai` thật.

- [ ] **Step 4: Checkpoint.** Không commit. Ghi `models.py` và migration `0007` vào danh sách bàn giao. **Không** chạy `alembic upgrade` lên DB `ai` thật; ghi việc này thành bước cần hỏi người dùng (Task 14).

---

### Task 5: Quyền sở hữu phiên chat (spec 3.3)

**Files:**
- Modify: `app/modules/tax_qa/domain/chat.py:39-41`
- Modify: `app/modules/tax_qa/application/ports.py` (thêm `has_reviewable_messages` vào `ChatRepository`)
- Modify: `app/infrastructure/persistence/chat_repository.py` (cài `has_reviewable_messages`)
- Modify: `app/modules/tax_qa/application/service.py:172-179` (`history`)
- Modify: `app/modules/tax_qa/api.py` (`get_chat_history` truyền `can_review`)
- Create: `tests/unit/test_chat_ownership.py`

**Interfaces:**
- Consumes: `allowed(principal, "chat_review", settings)` (Task 2).
- Produces:
  - `check_owner(chat: SessionRecord, user_id: int | None, *, reviewer: bool = False) -> None`, raise `AccessDenied(code="not_session_owner")`
  - `ChatRepository.has_reviewable_messages(session_id: str) -> bool`
  - `ChatService.history(session_id: str, user_id: int | None = None, can_review: bool = False) -> dict`

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_chat_ownership.py`:

```python
"""Spec 3.3: users read only their own sessions; reviewers also read sessions that carry review work."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.tax_qa.application.service import ChatService
from app.modules.tax_qa.domain.chat import SessionRecord, check_owner
from app.shared.errors import AccessDenied
from tests.unit.test_chat_application import FakeUnitOfWork

A, B, SERVICE = 7, 8, None


def session(owner):
    return SessionRecord("s", owner, "t", "active", {})


@pytest.mark.parametrize(
    ("caller", "owner", "ok"),
    [(A, A, True), (B, A, False), (SERVICE, A, False), (A, SERVICE, False), (B, SERVICE, False), (SERVICE, SERVICE, True)],
)
def test_ownership_table(caller, owner, ok):
    if ok:
        check_owner(session(owner), caller)
    else:
        with pytest.raises(AccessDenied) as exc:
            check_owner(session(owner), caller)
        assert exc.value.code == "not_session_owner"


@pytest.mark.parametrize("owner", [A, SERVICE])
def test_reviewer_exception_applies_to_users_only(owner):
    check_owner(session(owner), B, reviewer=True)
    with pytest.raises(AccessDenied):
        check_owner(session(owner), SERVICE, reviewer=True)


async def test_history_lets_a_reviewer_read_only_sessions_with_review_work():
    repo = SimpleNamespace(
        get_session=AsyncMock(return_value=session(A)),
        has_reviewable_messages=AsyncMock(return_value=True),
        messages_with_citations=AsyncMock(return_value=[]),
    )
    service = ChatService(lambda: FakeUnitOfWork(repo), AsyncMock(), 4)
    assert (await service.history("s", B, can_review=True))["session_id"] == "s"
    repo.has_reviewable_messages.return_value = False
    with pytest.raises(AccessDenied):
        await service.history("s", B, can_review=True)
    with pytest.raises(AccessDenied):
        await service.history("s", B, can_review=False)
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_chat_ownership.py -q`
Expected: FAIL. Ô `(B, A, False)` không raise vì `check_owner` cũ bỏ qua; `history()` không nhận `can_review`.

- [ ] **Step 3: Cài đặt**

`app/modules/tax_qa/domain/chat.py`, thay hàm `check_owner`:

```python
def check_owner(chat: SessionRecord, user_id: int | None, *, reviewer: bool = False) -> None:
    """user_id None is a service principal; sessions with user_id NULL belong to service principals."""
    if chat.user_id == user_id:
        return
    if reviewer and user_id is not None:
        return
    raise AccessDenied("Chat session belongs to another user", code="not_session_owner")
```

`app/modules/tax_qa/application/ports.py`, trong `ChatRepository` thêm sau `get_message`:

```python
    async def has_reviewable_messages(self, session_id: str) -> bool: ...
```

`app/infrastructure/persistence/chat_repository.py`:
- Import đổi thành `from sqlalchemy import exists, func, or_, select, update`.
- Thêm method vào `SqlAlchemyChatRepository` sau `get_message`:

```python
    async def has_reviewable_messages(self, session_id: str) -> bool:
        return bool(
            await self.session.scalar(
                select(
                    exists().where(
                        ChatMessage.session_id == session_id,
                        or_(
                            ChatMessage.needs_expert.is_(True),
                            ChatMessage.review_status.in_(("pending", "approved", "rejected")),
                        ),
                    )
                )
            )
        )
```

`app/modules/tax_qa/application/service.py`, thay `history`:

```python
    async def history(self, session_id: str, user_id: int | None = None, can_review: bool = False) -> dict:
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_session(session_id)
            if chat is None:
                raise NotFound("Chat session not found")
            reviewer = (
                can_review
                and chat.user_id != user_id
                and await uow.chat.has_reviewable_messages(session_id)
            )
            check_owner(chat, user_id, reviewer=reviewer)
            messages = await uow.chat.messages_with_citations(session_id)
            return {"session_id": session_id, "title": chat.title, "status": chat.status, "messages": messages}
```

`app/modules/tax_qa/api.py`:
- Import thêm `from app.auth import allowed` và `from app.config import Settings, get_settings`.
- Sửa `get_chat_history`:

```python
@router.get("/{session_id}", dependencies=CHAT)
async def get_chat_history(
    session_id: str,
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.history(
        session_id, principal.user_ref, can_review=allowed(principal, "chat_review", settings)
    )
```

- [ ] **Step 4: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_chat_ownership.py tests/unit/test_chat_application.py -q`
Expected: PASS. `test_wrong_owner_exits_without_committing_or_running_workflow` vẫn qua vì 7 ≠ 8.

- [ ] **Step 5: Checkpoint.** Không commit. Ghi 5 file trên và 1 file test vào danh sách bàn giao.

---

### Task 6: Khóa phiên chat

**Files:**
- Modify: `app/modules/tax_qa/application/ports.py` (thêm 2 method)
- Modify: `app/infrastructure/persistence/chat_repository.py` (cài 2 method)
- Modify: `app/modules/tax_qa/application/service.py:28-170` (`__init__`, `ask`, `_answer`, `_release_lock`)
- Modify: `app/bootstrap.py:66-69`
- Modify: `tests/unit/test_chat_application.py` (fake có thêm khóa)
- Create: `tests/integration/test_chat_session_lock.py`

**Interfaces:**
- Produces:
  - `ChatRepository.acquire_session_lock(session_id: str, until: datetime, now: datetime) -> bool`
  - `ChatRepository.release_session_lock(session_id: str) -> None`
  - `ChatService(..., product_reader=None, session_lock_seconds: float = 70.0)`
  - Khi phiên bận, raise `Conflict(code="session_busy")`

- [ ] **Step 1: Viết test unit hỏng**

Trong `tests/unit/test_chat_application.py`, thêm vào **mọi** `SimpleNamespace` có `get_or_create_session`:
`acquire_session_lock=AsyncMock(return_value=True), release_session_lock=AsyncMock(),`

Thêm vào mọi `SimpleNamespace` có `save_exchange`:
`release_session_lock=AsyncMock(),`

Sửa `test_workflow_failure_does_not_open_a_reply_transaction` như sau. Khi lỗi, service mở một transaction **chỉ để nhả khóa**, không lưu câu trả lời. Đổi `assert len(created) == 1` thành:

```python
    assert len(created) == 2 and not uow.open
    uow.chat.release_session_lock.assert_awaited_once_with("s")
    assert not hasattr(uow.chat, "save_exchange")
```

Thêm test mới ở cuối file:

```python
async def test_busy_session_is_rejected_before_the_workflow_runs():
    uow = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
            acquire_session_lock=AsyncMock(return_value=False),
        )
    )
    workflow = AsyncMock()
    with pytest.raises(Conflict) as exc:
        await ChatService(lambda: uow, workflow, 4).ask("s", "Question", {}, 7)
    assert exc.value.code == "session_busy"
    workflow.assert_not_awaited()
    uow.commit.assert_not_awaited()


async def test_successful_answer_releases_the_lock_in_the_save_transaction():
    load = FakeUnitOfWork(
        SimpleNamespace(
            get_or_create_session=AsyncMock(return_value=SessionRecord("s", 7, "Title", "active", {})),
            acquire_session_lock=AsyncMock(return_value=True),
            recent_history=AsyncMock(return_value=[]),
        )
    )
    save = FakeUnitOfWork(
        SimpleNamespace(
            save_exchange=AsyncMock(return_value="r"), set_session_status=AsyncMock(), release_session_lock=AsyncMock()
        )
    )
    uows = iter([load, save])
    service = ChatService(lambda: next(uows), AsyncMock(return_value={"answer": "A"}), 4, session_lock_seconds=30)
    await service.ask("s", "Question", {}, 7)
    until, now = load.chat.acquire_session_lock.await_args.args[1:]
    assert 29 <= (until - now).total_seconds() <= 31
    save.chat.release_session_lock.assert_awaited_once_with("s")
```

Import thêm ở đầu file: `from app.shared.errors import AccessDenied, Conflict`.

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_chat_application.py -q`
Expected: FAIL. Test mới báo `DID NOT RAISE Conflict`; `ChatService` báo `TypeError: unexpected keyword 'session_lock_seconds'`.

- [ ] **Step 3: Cài đặt port và repository**

`ports.py`, trong `ChatRepository` thêm:

```python
    async def acquire_session_lock(self, session_id: str, until: datetime, now: datetime) -> bool: ...
    async def release_session_lock(self, session_id: str) -> None: ...
```

`chat_repository.py`, trong `SqlAlchemyChatRepository` thêm:

```python
    async def acquire_session_lock(self, session_id: str, until: datetime, now: datetime) -> bool:
        # Atomic: a concurrent request waits on the row lock, then sees the new locked_until and is refused.
        result = await self.session.execute(
            update(ChatSession)
            .where(
                ChatSession.id == session_id,
                or_(ChatSession.locked_until.is_(None), ChatSession.locked_until <= now),
            )
            .values(locked_until=until)
            .returning(ChatSession.id)
        )
        return result.scalar_one_or_none() is not None

    async def release_session_lock(self, session_id: str) -> None:
        await self.session.execute(
            update(ChatSession)
            .where(ChatSession.id == session_id)
            .values(locked_until=None, updated_at=datetime.now(UTC))
        )
```

- [ ] **Step 4: Cài đặt service**

`service.py`:
- Import đổi thành `from datetime import UTC, date, datetime, timedelta`.
- Thêm `Conflict` vào import `app.shared.errors` (đã có sẵn).

`__init__`:

```python
    def __init__(self, uow_factory: UnitOfWorkFactory, workflow: QAWorkflow, history_max_turns: int,
                 product_reader: ProductReader | None = None, session_lock_seconds: float = 70.0) -> None:
        self.uow_factory = uow_factory
        self.workflow = workflow
        self.history_max_turns = history_max_turns
        self.product_reader = product_reader
        self.session_lock_seconds = session_lock_seconds
```

Tách `ask`:
1. **Cắt nguyên văn** các dòng hiện tại từ `trace.record("chat_history_load", ...)` (dòng 61) tới hết `return {...}` (dòng 169–170). Dán vào method mới:

```python
    async def _answer(
        self, session_id: str, question: str, on_date: date | None, product_ids: list[int] | None,
        history: list[dict], context: dict, trace: TraceContext, request_started: float,
    ) -> dict:
        # <dòng 61–170 của ask(), giữ nguyên thụt lề 8 khoảng trắng>
```

2. Trong phần vừa dán, ở khối `async with self.uow_factory() as uow:` cuối (lưu kết quả), thêm `await uow.chat.release_session_lock(session_id)` ngay trước `await uow.commit()`.

3. Phần còn lại của `ask` thành:

```python
    async def ask(
        self, session_id: str, question: str, company_context: dict, user_id: int | None, on_date: date | None = None,
        product_ids: list[int] | None = None,
    ) -> dict:
        request_started = time.perf_counter()
        trace = TraceContext(flow="tax_qa", session_id=session_id)
        async with self.uow_factory() as uow:
            chat = await uow.chat.get_or_create_session(session_id, user_id, company_context, question)
            check_owner(chat, user_id)
            now = datetime.now(UTC)
            if not await uow.chat.acquire_session_lock(
                session_id, now + timedelta(seconds=self.session_lock_seconds), now
            ):
                raise Conflict("Phiên chat đang xử lý một câu hỏi khác; vui lòng chờ.", code="session_busy")
            history = await uow.chat.recent_history(session_id, self.history_max_turns)
            context = confirmed_company_context(
                {
                    "question": question,
                    "history": history,
                    "company_context": company_context or chat.company_context or {},
                }
            )
            if context != (chat.company_context or {}):
                # Reuse the repository's existing profile update in the same owned transaction.
                await uow.chat.get_or_create_session(session_id, user_id, context, question)
            await uow.commit()
        try:
            return await self._answer(session_id, question, on_date, product_ids, history, context, trace,
                                      request_started)
        except BaseException:
            await self._release_lock(session_id)
            raise

    async def _release_lock(self, session_id: str) -> None:
        try:
            async with self.uow_factory() as uow:
                await uow.chat.release_session_lock(session_id)
                await uow.commit()
        except Exception:
            log.exception("could not release chat session lock %s; it expires on its own", session_id)
```

`app/bootstrap.py`: trong `get_chat_service`, sửa lời gọi `ChatService(...)`:

```python
    return ChatService(
        partial(SqlAlchemyChatUnitOfWork, get_session_factory()), workflow, deps.settings.history_max_turns,
        product_reader=reader,
        session_lock_seconds=deps.settings.chat_deadline_seconds + deps.settings.chat_session_lock_margin_seconds,
    )
```

- [ ] **Step 5: Viết test integration cho khóa trên Postgres thật**

`tests/integration/test_chat_session_lock.py`:

```python
"""The session lock is atomic and expires on its own (Review Focus 2)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.infrastructure.persistence.chat_repository import SqlAlchemyChatRepository
from app.infrastructure.persistence.models import ChatSession

pytestmark = pytest.mark.integration


async def test_second_lock_is_refused_until_release_or_expiry(session_factory) -> None:
    async with session_factory() as session:
        session.add(ChatSession(id="lock-1", user_id=7, title="t", status="active", company_context={}))
        await session.commit()
    now = datetime.now(UTC)
    async with session_factory() as session:
        repo = SqlAlchemyChatRepository(session)
        assert await repo.acquire_session_lock("lock-1", now + timedelta(seconds=70), now) is True
        await session.commit()
    async with session_factory() as session:
        repo = SqlAlchemyChatRepository(session)
        assert await repo.acquire_session_lock("lock-1", now + timedelta(seconds=70), now) is False
        later = now + timedelta(seconds=71)
        assert await repo.acquire_session_lock("lock-1", later + timedelta(seconds=70), later) is True
        await repo.release_session_lock("lock-1")
        await session.commit()
    async with session_factory() as session:
        repo = SqlAlchemyChatRepository(session)
        assert await repo.acquire_session_lock("lock-1", now + timedelta(seconds=70), now) is True
```

- [ ] **Step 6: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_chat_application.py tests/unit/test_chat_ownership.py -q`
Expected: PASS

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_chat_session_lock.py -q`
Expected: PASS

- [ ] **Step 7: Checkpoint.** Không commit. Ghi 4 file app và 2 file test vào danh sách bàn giao.

---

### Task 7: Idempotency cho `POST /ai/chat`

**Files:**
- Create: `app/modules/tax_qa/application/idempotency.py`
- Create: `app/infrastructure/persistence/idempotency_store.py`
- Modify: `app/bootstrap.py` (thêm `get_idempotency_store`)
- Modify: `app/modules/tax_qa/api.py` (`create_chat`)
- Modify: `tests/conftest.py` (thêm `FakeIdempotencyStore`, `add_idempotency_key`)
- Modify: các test gọi `POST /ai/chat`: `tests/unit/test_answer_grounding.py`, `tests/unit/test_application_http_errors.py`, `tests/integration/{test_api_flow,test_conversation_chat,test_product_chat,test_jev_chat_api}.py`
- Create: `tests/unit/test_chat_idempotency.py`, `tests/integration/test_idempotency_store.py`

**Interfaces:**
- Consumes: bảng `chat_idempotency_keys` (Task 4); `InvalidInput`, `Conflict` có `code` (Task 1).
- Produces:
  - `Claim(state, response)`
  - Protocol `IdempotencyStore` với `claim(principal, key, request_hash, now, expires_at, stale_before) -> Claim`, `complete(principal, key, message_id, response)`, `release(principal, key)`
  - `request_hash(payload: dict) -> str`
  - `run_once(store, principal, key, payload, call, *, ttl, running_timeout, now=None) -> dict`
  - `SqlAlchemyIdempotencyStore(session_factory)`
  - `app.bootstrap.get_idempotency_store()`

- [ ] **Step 1: Viết test unit hỏng**

Thêm vào cuối `tests/conftest.py`:

```python
class FakeIdempotencyStore:
    """In-memory IdempotencyStore with the same state machine as the SQL store."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], dict] = {}

    async def claim(self, principal, key, request_hash, now, expires_at, stale_before):
        from app.modules.tax_qa.application.idempotency import Claim

        row = self.rows.get((principal, key))
        if row and row["expires_at"] <= now:
            row = None
        if row is None or (
            row["status"] == "running" and row["created_at"] < stale_before and row["hash"] == request_hash
        ):
            self.rows[(principal, key)] = {
                "hash": request_hash, "status": "running", "created_at": now, "expires_at": expires_at
            }
            return Claim("new")
        if row["hash"] != request_hash:
            return Claim("mismatch")
        return Claim("done", row["response"]) if row["status"] == "done" else Claim("running")

    async def complete(self, principal, key, message_id, response):
        self.rows[(principal, key)].update(status="done", message_id=message_id, response=response)

    async def release(self, principal, key):
        if self.rows.get((principal, key), {}).get("status") == "running":
            del self.rows[(principal, key)]


async def add_idempotency_key(request) -> None:
    """httpx request hook: a fresh Idempotency-Key per chat submission, as the platform FE sends."""
    from uuid import uuid4

    if request.method == "POST" and request.url.path == "/ai/chat" and "idempotency-key" not in request.headers:
        request.headers["Idempotency-Key"] = str(uuid4())
```

`tests/unit/test_chat_idempotency.py`:

```python
"""Spec 4.1: the same Idempotency-Key never runs the pipeline twice."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from app.auth import Principal, require_internal_jwt
from app.bootstrap import get_chat_service, get_idempotency_store
from app.entrypoints.errors import install_error_handlers
from app.modules.tax_qa.api import router
from app.modules.tax_qa.application.idempotency import request_hash, run_once
from app.shared.errors import Conflict, InvalidInput, ServiceUnavailable
from tests.conftest import FakeIdempotencyStore

TTL, RUNNING = timedelta(hours=24), timedelta(seconds=70)
NOW = datetime(2026, 10, 28, tzinfo=UTC)


async def test_done_key_returns_stored_response_without_calling_again():
    store, call = FakeIdempotencyStore(), AsyncMock(return_value={"message_id": "m1", "answer": "A"})
    first = await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    second = await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert first == second == {"message_id": "m1", "answer": "A"}
    call.assert_awaited_once()


async def test_running_key_conflicts_and_changed_body_is_rejected():
    store = FakeIdempotencyStore()
    await store.claim("7", "k", request_hash({"q": 1}), NOW, NOW + TTL, NOW - RUNNING)
    with pytest.raises(Conflict) as running:
        await run_once(store, "7", "k", {"q": 1}, AsyncMock(), ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert running.value.code == "request_in_progress"
    with pytest.raises(InvalidInput) as reused:
        await run_once(store, "7", "k", {"q": 2}, AsyncMock(), ttl=TTL, running_timeout=RUNNING, now=NOW)
    assert reused.value.code == "idempotency_key_reused"


async def test_failed_attempt_releases_the_key_so_the_same_key_can_retry():
    store = FakeIdempotencyStore()
    with pytest.raises(ServiceUnavailable):
        await run_once(store, "7", "k", {"q": 1}, AsyncMock(side_effect=ServiceUnavailable("erp")),
                       ttl=TTL, running_timeout=RUNNING, now=NOW)
    retry = AsyncMock(return_value={"message_id": "m2"})
    assert (await run_once(store, "7", "k", {"q": 1}, retry, ttl=TTL, running_timeout=RUNNING, now=NOW))[
        "message_id"
    ] == "m2"


async def test_keys_are_scoped_per_principal_and_expire():
    store = FakeIdempotencyStore()
    call = AsyncMock(side_effect=[{"message_id": "a"}, {"message_id": "b"}, {"message_id": "c"}])
    await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    await run_once(store, "8", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=NOW)
    later = NOW + TTL + timedelta(seconds=1)
    assert (await run_once(store, "7", "k", {"q": 1}, call, ttl=TTL, running_timeout=RUNNING, now=later))[
        "message_id"
    ] == "c"


def chat_app(principal: Principal, store: FakeIdempotencyStore, ask: AsyncMock) -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[require_internal_jwt] = lambda: principal
    app.dependency_overrides[get_chat_service] = lambda: SimpleNamespace(ask=ask)
    app.dependency_overrides[get_idempotency_store] = lambda: store
    return app


REPLY = {"session_id": "s", "message_id": "00000000-0000-0000-0000-000000000001", "answer": "A",
         "confidence": 0.9, "needs_expert": False, "intent": "tax_question", "trace_id": "t"}


async def post(app: FastAPI, headers: dict) -> httpx.Response:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.post("/ai/chat", json={"session_id": "s", "question": "Q"}, headers=headers)


async def test_user_must_send_idempotency_key_and_a_replay_does_not_ask_twice():
    ask = AsyncMock(return_value=REPLY)
    app = chat_app(Principal("7"), FakeIdempotencyStore(), ask)
    missing = await post(app, {})
    assert missing.status_code == 422 and missing.json()["code"] == "invalid_input"
    first = await post(app, {"Idempotency-Key": "k1"})
    second = await post(app, {"Idempotency-Key": "k1"})
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    ask.assert_awaited_once()


async def test_service_principal_may_omit_the_key():
    ask = AsyncMock(return_value=REPLY)
    assert (await post(chat_app(Principal("ai-test-ui"), FakeIdempotencyStore(), ask), {})).status_code == 200
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_chat_idempotency.py -q`
Expected: FAIL, `ModuleNotFoundError: app.modules.tax_qa.application.idempotency`

- [ ] **Step 3: Cài đặt phần application**

`app/modules/tax_qa/application/idempotency.py`:

```python
"""Replay-safe chat submissions keyed by (principal, Idempotency-Key) (spec 4.1)."""

import hashlib
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

from app.shared.errors import Conflict, InvalidInput


@dataclass(frozen=True)
class Claim:
    state: Literal["new", "done", "running", "mismatch"]
    response: dict | None = None


class IdempotencyStore(Protocol):
    async def claim(
        self, principal: str, key: str, request_hash: str, now: datetime, expires_at: datetime,
        stale_before: datetime,
    ) -> Claim: ...
    async def complete(self, principal: str, key: str, message_id: str | None, response: dict) -> None: ...
    async def release(self, principal: str, key: str) -> None: ...


def request_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


async def run_once(
    store: IdempotencyStore,
    principal: str,
    key: str,
    payload: dict,
    call: Callable[[], Awaitable[dict]],
    *,
    ttl: timedelta,
    running_timeout: timedelta,
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(UTC)
    claim = await store.claim(principal, key, request_hash(payload), now, now + ttl, now - running_timeout)
    if claim.state == "mismatch":
        raise InvalidInput("Idempotency-Key đã được dùng cho một nội dung khác.", code="idempotency_key_reused")
    if claim.state == "running":
        raise Conflict("Yêu cầu với Idempotency-Key này đang được xử lý.", code="request_in_progress")
    if claim.state == "done":
        return claim.response or {}
    try:
        response = await call()
    except BaseException:
        # Nothing was stored for the user, so the same key may be retried.
        await store.release(principal, key)
        raise
    await store.complete(principal, key, response.get("message_id"), response)
    return response
```

- [ ] **Step 4: Cài đặt store SQL và dependency**

`app/infrastructure/persistence/idempotency_store.py`:

```python
"""PostgreSQL IdempotencyStore over chat_idempotency_keys; each call is its own short transaction."""

from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.persistence.models import ChatIdempotencyKey as Row
from app.modules.tax_qa.application.idempotency import Claim


class SqlAlchemyIdempotencyStore:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def claim(self, principal, key, request_hash, now: datetime, expires_at: datetime,
                    stale_before: datetime) -> Claim:
        async with self.session_factory() as session:
            await session.execute(delete(Row).where(Row.expires_at <= now))
            taken_over = await session.execute(
                update(Row)
                .where(Row.principal == principal, Row.key == key, Row.status == "running",
                       Row.request_hash == request_hash, Row.created_at < stale_before)
                .values(created_at=now, expires_at=expires_at)
                .returning(Row.key)
            )
            inserted = None
            if taken_over.scalar_one_or_none() is None:
                inserted = (
                    await session.execute(
                        insert(Row)
                        .values(principal=principal, key=key, request_hash=request_hash, status="running",
                                created_at=now, expires_at=expires_at)
                        .on_conflict_do_nothing()
                        .returning(Row.key)
                    )
                ).scalar_one_or_none()
                if inserted is None:
                    row = (
                        await session.execute(select(Row).where(Row.principal == principal, Row.key == key))
                    ).scalar_one_or_none()
                    await session.commit()
                    if row is None:
                        return Claim("running")  # deleted between the insert and the read; the client retries
                    if row.request_hash != request_hash:
                        return Claim("mismatch")
                    return Claim("done", row.response) if row.status == "done" else Claim("running")
            await session.commit()
            return Claim("new")

    async def complete(self, principal, key, message_id, response) -> None:
        async with self.session_factory() as session:
            await session.execute(
                update(Row)
                .where(Row.principal == principal, Row.key == key)
                .values(status="done", message_id=message_id, response=response)
            )
            await session.commit()

    async def release(self, principal, key) -> None:
        async with self.session_factory() as session:
            await session.execute(
                delete(Row).where(Row.principal == principal, Row.key == key, Row.status == "running")
            )
            await session.commit()
```

`app/bootstrap.py`: thêm import `from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore` và hàm:

```python
def get_idempotency_store() -> SqlAlchemyIdempotencyStore:
    return SqlAlchemyIdempotencyStore(get_session_factory())
```

- [ ] **Step 5: Nối vào API**

`app/modules/tax_qa/api.py`:
- Import thêm:
  - `from datetime import timedelta`
  - `from fastapi import Header`
  - `from app.bootstrap import get_chat_service, get_idempotency_store`
  - `from app.modules.tax_qa.application.idempotency import IdempotencyStore, run_once`
  - `from app.shared.errors import InvalidInput`
- Thay `create_chat`:

```python
@router.post("", response_model=ChatResponse, dependencies=CHAT)
async def create_chat(
    request: ChatRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=100),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: ChatService = Depends(get_chat_service),
    store: IdempotencyStore = Depends(get_idempotency_store),
) -> dict:
    if principal.is_user and not idempotency_key:
        raise InvalidInput("Idempotency-Key header is required", code="invalid_input")
    started = time.perf_counter()

    async def answer() -> dict:
        result = await service.ask(
            request.session_id,
            request.question,
            request.company_context.model_dump(exclude_none=True),
            principal.user_ref,
            request.as_of_date,
            **({"product_ids": request.product_ids} if request.product_ids else {}),
        )
        return ChatResponse(**result).model_dump(mode="json")

    if idempotency_key:
        body = await run_once(
            store, principal.user_id, idempotency_key, request.model_dump(mode="json"), answer,
            ttl=timedelta(hours=settings.chat_idempotency_ttl_hours),
            running_timeout=timedelta(
                seconds=settings.chat_deadline_seconds + settings.chat_session_lock_margin_seconds
            ),
        )
    else:
        body = await answer()
    response.headers["Server-Timing"] = f"chat;dur={(time.perf_counter() - started) * 1000:.3f}"
    return body
```

- [ ] **Step 6: Cập nhật test cũ có gọi `POST /ai/chat`**

Liệt kê bằng: `rg -n '"/ai/chat"' tests/unit tests/integration`

- **Test unit** (`test_answer_grounding.py`, `test_application_http_errors.py`):
  - Thêm `app.dependency_overrides[get_idempotency_store] = lambda: FakeIdempotencyStore()`, import từ `app.bootstrap` và `tests.conftest`.
  - Ở `test_application_http_errors.py`, thay `SimpleNamespace(user_ref=7)` bằng `Principal("7")` (import từ `app.auth`), vì `require_policy` đọc `.roles` và `.is_user`.
  - Thêm header `{"Idempotency-Key": "k"}` vào mọi `client.post("/ai/chat", ...)` của người dùng.
- **Test integration** (`test_api_flow.py`, `test_conversation_chat.py`, `test_product_chat.py`, `test_jev_chat_api.py`):
  - Ở fixture tạo `httpx.AsyncClient`, thêm `event_hooks={"request": [add_idempotency_key]}` (import từ `tests.conftest`).
  - **Bắt buộc** thêm `app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)`. Nếu thiếu, store mặc định ghi vào DB `ai` thật trong `.env`.

- [ ] **Step 7: Viết test integration cho store**

`tests/integration/test_idempotency_store.py`:

```python
"""SqlAlchemyIdempotencyStore against PostgreSQL: claim, replay, mismatch, expiry, stale takeover."""

from datetime import UTC, datetime, timedelta

import pytest

from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore

pytestmark = pytest.mark.integration
NOW = datetime(2026, 10, 28, 9, tzinfo=UTC)
TTL, STALE = timedelta(hours=24), timedelta(seconds=70)


async def claim(store, key="k", digest="h1", now=NOW):
    return await store.claim("7", key, digest, now, now + TTL, now - STALE)


async def test_claim_complete_replay_mismatch_and_expiry(session_factory) -> None:
    store = SqlAlchemyIdempotencyStore(session_factory)
    assert (await claim(store)).state == "new"
    assert (await claim(store)).state == "running"
    assert (await claim(store, digest="h2")).state == "mismatch"
    await store.complete("7", "k", "00000000-0000-0000-0000-000000000001", {"answer": "A"})
    done = await claim(store)
    assert done.state == "done" and done.response == {"answer": "A"}
    assert (await claim(store, now=NOW + TTL + timedelta(seconds=1))).state == "new"


async def test_release_and_stale_running_takeover(session_factory) -> None:
    store = SqlAlchemyIdempotencyStore(session_factory)
    assert (await claim(store, key="r")).state == "new"
    await store.release("7", "r")
    assert (await claim(store, key="r")).state == "new"
    assert (await claim(store, key="r", now=NOW + STALE + timedelta(seconds=1))).state == "new"
```

- [ ] **Step 8: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit -q`
Expected: PASS

Run lần lượt, không song song: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_idempotency_store.py tests/integration/test_api_flow.py tests/integration/test_conversation_chat.py tests/integration/test_jev_chat_api.py -q`
Expected: PASS. Nếu `ai_test` không chạy thì test tự skip; khi đó ghi rõ "chưa chạy integration" ở Task 14.

- [ ] **Step 9: Checkpoint.** Không commit. Ghi 4 file app, `tests/conftest.py`, 2 test mới và các test đã sửa vào danh sách bàn giao.

---

### Task 8: Danh sách phiên, hàng đợi duyệt, duyệt theo `sub`

**Files:**
- Modify: `app/entrypoints/schemas.py` (`ExpertReviewRequest` bỏ `reviewer_id`; thêm DTO trang)
- Modify: `app/modules/tax_qa/application/ports.py`, `app/infrastructure/persistence/chat_repository.py` (`list_sessions`, `review_queue`)
- Modify: `app/modules/tax_qa/application/service.py` (`sessions`, `review_queue`)
- Modify: `app/entrypoints/legacy_chat.py` (bọc thêm hai method)
- Modify: `app/modules/tax_qa/api.py` (2 route mới **trước** `/{session_id}`; `expert_review` dùng `sub`)
- Modify: `tests/unit/test_route_policies.py` (thêm 2 dòng `EXPECTED`)
- Modify: `tests/integration/test_api_flow.py:140-152`, `tests/integration/test_jev_chat_api.py:175` (bỏ `reviewer_id`)
- Create: `tests/integration/test_chat_platform_api.py`

**Interfaces:**
- Consumes: `check_owner` (Task 5), `allowed` (Task 2), `add_idempotency_key`, `SqlAlchemyIdempotencyStore` (Task 7).
- Produces:
  - `ChatRepository.list_sessions(user_id: int | None, offset: int, limit: int) -> list[dict]`
  - `ChatRepository.review_queue(status: str, offset: int, limit: int) -> list[dict]`
  - `ChatService.sessions(user_id, page, size) -> dict`
  - `ChatService.review_queue(status, page, size) -> dict`
  - DTO `ChatSessionPage`, `ReviewQueuePage`

- [ ] **Step 1: Viết test integration hỏng**

`tests/integration/test_chat_platform_api.py`:

```python
"""Sidebar, reviewer queue and review-by-JWT through HTTP on PostgreSQL; the QA workflow is a stub."""

from datetime import UTC, datetime, timedelta
from functools import partial

import httpx
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import get_settings
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.infrastructure.persistence.models import ChatMessage, ChatSession
from app.main import app
from app.modules.tax_qa.application.service import ChatService
from tests.conftest import add_idempotency_key

pytestmark = pytest.mark.integration
ASKER, OTHER, REVIEWER = 3, 4, 5


@pytest.fixture
async def http(session_factory):
    async def workflow(request, trace):
        return {"answer": "Cần chuyên gia.", "needs_expert": True, "confidence": 0.3, "intent": "tax_question",
                "trace_id": trace.trace_id, "status": "answered"}

    app.dependency_overrides[get_chat_service] = lambda: ChatService(
        partial(SqlAlchemyChatUnitOfWork, session_factory), workflow, 4
    )
    app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)

    def client(sub: int, *roles: str) -> httpx.AsyncClient:
        token = create_internal_token(get_settings(), user_id=str(sub), roles=list(roles))
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test",
            headers={"Authorization": f"Bearer {token}"}, event_hooks={"request": [add_idempotency_key]},
        )

    yield client
    app.dependency_overrides.clear()


async def test_sessions_list_only_shows_the_callers_sessions(http, session_factory) -> None:
    now = datetime.now(UTC)
    async with session_factory() as s:
        s.add_all([
            ChatSession(id="mine-old", user_id=ASKER, title="Cũ", status="active", company_context={},
                        updated_at=now - timedelta(hours=2)),
            ChatSession(id="mine-new", user_id=ASKER, title="Mới", status="active", company_context={},
                        updated_at=now),
            ChatSession(id="theirs", user_id=OTHER, title="Khác", status="active", company_context={}),
        ])
        s.add(ChatMessage(session_id="mine-new", role="user", content="  câu   hỏi " + "x" * 300))
        await s.commit()
    async with http(ASKER, "ACCOUNTANT") as client:
        response = await client.get("/ai/chat/sessions", params={"size": 10})
    assert response.status_code == 200, response.text  # not swallowed by /{session_id}
    items = response.json()["items"]
    assert [i["id"] for i in items] == ["mine-new", "mine-old"]
    assert items[0]["last_message_excerpt"].startswith("câu hỏi x") and len(items[0]["last_message_excerpt"]) == 200
    assert items[1]["last_message_excerpt"] is None


async def test_question_to_review_queue_to_approval_seen_by_the_asker(http) -> None:
    async with http(ASKER, "ACCOUNTANT") as asker:
        asked = await asker.post("/ai/chat", json={"session_id": "rq-1", "question": "Thuế TNDN của tôi?"})
        assert asked.status_code == 200, asked.text
        assert (await asker.get("/ai/chat/review-queue")).json()["code"] == "role_forbidden"
    message_id = asked.json()["message_id"]
    async with http(OTHER, "ACCOUNTANT") as other:
        assert (await other.get("/ai/chat/rq-1")).status_code == 403
    async with http(REVIEWER, "TAX_REVIEWER") as reviewer:
        queue = (await reviewer.get("/ai/chat/review-queue")).json()["items"]
        item = next(i for i in queue if i["message_id"] == message_id)
        assert item["question"] == "Thuế TNDN của tôi?" and item["asked_by"] == ASKER
        assert (await reviewer.get("/ai/chat/rq-1")).status_code == 200  # reviewer exception
        # An old client still sending reviewer_id must not choose who is recorded as the reviewer.
        reviewed = await reviewer.post(
            "/ai/chat/rq-1/expert-review", json={"message_id": message_id, "reviewer_id": 999, "approved": True}
        )
        assert reviewed.status_code == 200, reviewed.text
    async with http(ASKER, "ACCOUNTANT") as asker:
        history = (await asker.get("/ai/chat/rq-1")).json()["messages"]
    answer = next(m for m in history if m["message_id"] == message_id)
    assert answer["review_status"] == "approved"
    assert answer["reviewed_by"] == REVIEWER  # from JWT sub, body reviewer_id ignored
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_chat_platform_api.py -q`
Expected: FAIL. `/ai/chat/sessions` trả 404 "Chat session not found"; `reviewed_by == 999`.

- [ ] **Step 3: DTO**

`app/entrypoints/schemas.py`:
- Trong `ExpertReviewRequest`, xóa dòng `reviewer_id: int = Field(gt=0)  # Spring Boot users.id`. Pydantic mặc định `extra="ignore"`, nên body cũ còn gửi `reviewer_id` vẫn được nhận và trường đó bị bỏ qua.
- Thêm sau `ChatFeedbackRequest`:

```python
class ChatSessionSummary(BaseModel):
    id: str
    title: str | None
    status: str
    updated_at: datetime
    last_message_excerpt: str | None = None


class ChatSessionPage(BaseModel):
    items: list[ChatSessionSummary]
    page: int
    size: int


class ReviewQueueItem(BaseModel):
    message_id: str
    session_id: str
    asked_by: int | None
    question: str | None
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    review_status: str
    needs_expert: bool
    created_at: datetime


class ReviewQueuePage(BaseModel):
    items: list[ReviewQueueItem]
    page: int
    size: int
```

Nếu import `datetime` chưa có trong file thì thêm: `from datetime import date, datetime`.

- [ ] **Step 4: Repository và port**

`ports.py`, trong `ChatRepository` thêm:

```python
    async def list_sessions(self, user_id: int | None, offset: int, limit: int) -> list[dict]: ...
    async def review_queue(self, status: str, offset: int, limit: int) -> list[dict]: ...
```

`chat_repository.py`: thêm hằng `EXCERPT_LENGTH = 200`, hàm module `excerpt` và hai method:

```python
def excerpt(text: str | None) -> str | None:
    return " ".join(text.split())[:EXCERPT_LENGTH] if text else None
```

```python
    async def list_sessions(self, user_id: int | None, offset: int, limit: int) -> list[dict]:
        owner = ChatSession.user_id == user_id if user_id is not None else ChatSession.user_id.is_(None)
        rows = list(
            await self.session.scalars(
                select(ChatSession).where(owner)
                .order_by(ChatSession.updated_at.desc(), ChatSession.id).offset(offset).limit(limit)
            )
        )
        last: dict[str, str] = {}
        if rows:
            latest = (
                select(ChatMessage.session_id, ChatMessage.content)
                .where(ChatMessage.session_id.in_([row.id for row in rows]))
                .distinct(ChatMessage.session_id)
                .order_by(ChatMessage.session_id, ChatMessage.created_at.desc())
            )
            last = {session_id: content for session_id, content in (await self.session.execute(latest)).all()}
        return [
            {"id": row.id, "title": row.title, "status": row.status, "updated_at": row.updated_at,
             "last_message_excerpt": excerpt(last.get(row.id))}
            for row in rows
        ]

    async def review_queue(self, status: str, offset: int, limit: int) -> list[dict]:
        if status == "pending":
            condition = or_(ChatMessage.needs_expert.is_(True), ChatMessage.review_status == "pending")
        else:
            condition = ChatMessage.review_status == status
        rows = (
            await self.session.execute(
                select(ChatMessage, ChatSession.user_id)
                .join(ChatSession, ChatSession.id == ChatMessage.session_id)
                .where(ChatMessage.role == "assistant", condition)
                .order_by(ChatMessage.created_at, ChatMessage.id).offset(offset).limit(limit)
            )
        ).all()
        items = []
        for message, asked_by in rows:
            question = await self.session.scalar(
                select(ChatMessage.content)
                .where(ChatMessage.session_id == message.session_id, ChatMessage.role == "user",
                       ChatMessage.created_at < message.created_at)
                .order_by(ChatMessage.created_at.desc()).limit(1)
            )
            citations = await self.session.scalars(
                select(ChatCitation).where(ChatCitation.message_id == message.id).order_by(ChatCitation.order_no)
            )
            items.append({
                "message_id": message.id, "session_id": message.session_id, "asked_by": asked_by,
                "question": question, "answer": message.content,
                "citations": [{"chunk_id": c.chunk_id, "document_number": c.document_number,
                               "structure_path": c.structure_path, "quote": c.quote, "label": c.label}
                              for c in citations],
                "caveats": message.caveats or [], "review_status": message.review_status,
                "needs_expert": message.needs_expert, "created_at": message.created_at,
            })
        return items
```

- [ ] **Step 5: Service, legacy wrapper và API**

`service.py`, thêm vào `ChatService`:

```python
    async def sessions(self, user_id: int | None, page: int, size: int) -> dict:
        async with self.uow_factory() as uow:
            items = await uow.chat.list_sessions(user_id, (page - 1) * size, size)
        return {"items": items, "page": page, "size": size}

    async def review_queue(self, status: str, page: int, size: int) -> dict:
        async with self.uow_factory() as uow:
            items = await uow.chat.review_queue(status, (page - 1) * size, size)
        return {"items": items, "page": page, "size": size}
```

`legacy_chat.py`: thêm hai dòng cuối class:

```python
    sessions = _http_errors(ApplicationChatService.sessions)
    review_queue = _http_errors(ApplicationChatService.review_queue)
```

`api.py`:
- Import thêm `from typing import Literal`, `from fastapi import Query` và `ChatSessionPage, ReviewQueuePage` từ `app.entrypoints.schemas`.
- **Đặt hai route sau đây ngay trên `@router.get("/products")`**, tức là trước `/{session_id}`:

```python
@router.get("/sessions", response_model=ChatSessionPage, dependencies=CHAT)
async def list_sessions(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=50),
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.sessions(principal.user_ref, page, size)


@router.get("/review-queue", response_model=ReviewQueuePage, dependencies=REVIEW)
async def review_queue(
    status: Literal["pending", "approved", "rejected"] = "pending",
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=50),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.review_queue(status, page, size)
```

- Sửa `expert_review`:

```python
@router.post("/{session_id}/expert-review", dependencies=REVIEW)
async def expert_review(
    session_id: str,
    review: ExpertReviewRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return await service.expert_review(
        session_id,
        str(review.message_id),
        review.reviewed_answer,
        principal.user_ref,  # chat_review is user-only, so this is never None
        review.approved,
        review.reason,
        [c.model_dump() for c in review.citations],
    )
```

`tests/unit/test_route_policies.py`: thêm vào `EXPECTED`:

```python
    ("GET", "/ai/chat/sessions"): "chat",
    ("GET", "/ai/chat/review-queue"): "chat_review",
```

- [ ] **Step 6: Sửa test integration cũ**

- `test_api_flow.py:142`: bỏ `"reviewer_id": 9,`. Dòng 152 đổi thành `assert history["messages"][1]["reviewed_by"] == 7` (vì `sub` là 7).
- `test_jev_chat_api.py:175`: bỏ `"reviewer_id": 9,`. Nếu file có assert `reviewed_by == 9` thì đổi thành `7`.

- [ ] **Step 7: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit -q`
Expected: PASS

Run lần lượt: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_chat_platform_api.py tests/integration/test_api_flow.py tests/integration/test_jev_chat_api.py -q`
Expected: PASS

- [ ] **Step 8: Checkpoint.** Không commit. Ghi 6 file app và 4 file test vào danh sách bàn giao.

---

### Task 9: Job có người tạo, `updated_at` và `GET /ai/jobs`

**Files:**
- Modify: `app/infrastructure/messaging/jobs.py` (`job_payload`, `create_job`, `claim_job`, `finish_job`, thêm `list_jobs`, `can_see`)
- Modify: `app/shared/ports.py`, `app/infrastructure/messaging/job_queue.py` (`created_by`)
- Modify: `app/modules/ingestion/ports.py:45`, `app/modules/ingestion/service.py:21-30`, `app/infrastructure/persistence/document_registry.py:15-34`
- Modify: `app/modules/ingestion/api.py`, `app/modules/tax_alert/api.py`, `app/modules/forecasting/api.py` (truyền `principal.user_ref`)
- Modify: `app/entrypoints/jobs.py`
- Modify: `tests/unit/test_route_policies.py` (thêm dòng `GET /ai/jobs`)
- Create: `tests/integration/test_jobs_api.py`

**Interfaces:**
- Consumes: `allowed(principal, "jobs_all", settings)`; cột `AIJob.created_by/updated_at` (Task 4).
- Produces:
  - `create_job(session, redis, job_type, scope, trace_id=None, created_by: int | None = None) -> AIJob`
  - `JobQueue.enqueue(job_type, scope, created_by: int | None = None) -> str`
  - `DocumentRegistry.register(document_id, metadata, replaces, created_by: int | None = None)`
  - `DocumentService.register(..., created_by=None)` và `DocumentService.upload(..., created_by=None)`
  - `list_jobs(session, *, owner, see_all, status=None, job_type=None, updated_after=None, offset=0, limit=50) -> list[AIJob]`
  - `can_see(job, owner, see_all) -> bool`
  - `job_payload` có thêm `created_by`, `updated_at`

- [ ] **Step 1: Viết test integration hỏng**

`tests/integration/test_jobs_api.py`:

```python
"""Job ownership and reconciliation polling (spec 6.1)."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fakeredis import aioredis as fakeredis_aio

from app.auth import create_internal_token
from app.config import get_settings
from app.infrastructure.messaging.jobs import create_job
from app.infrastructure.messaging.redis import redis_dependency
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.models import AIJob
from app.main import app

pytestmark = pytest.mark.integration


@pytest.fixture
async def http(session_factory):
    redis = fakeredis_aio.FakeRedis(decode_responses=True)

    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[redis_dependency] = lambda: redis

    def client(sub: str, *roles: str) -> httpx.AsyncClient:
        token = create_internal_token(get_settings(), user_id=sub, roles=list(roles))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"})

    client.redis = redis
    yield client
    app.dependency_overrides.clear()


async def test_users_see_only_their_jobs_and_owner_sees_all(http, session_factory) -> None:
    async with session_factory() as session:
        mine = await create_job(session, http.redis, "tax_scan", {}, created_by=3)
        theirs = await create_job(session, http.redis, "forecast", {}, created_by=4)
    async with http("3", "ACCOUNTANT") as accountant:
        listed = (await accountant.get("/ai/jobs")).json()["items"]
        assert [j["job_id"] for j in listed] == [mine.id]
        assert listed[0]["created_by"] == 3 and listed[0]["updated_at"]
        assert (await accountant.get(f"/ai/jobs/{theirs.id}")).status_code == 404
    async with http("1", "OWNER") as owner:
        assert {j["job_id"] for j in (await owner.get("/ai/jobs")).json()["items"]} >= {mine.id, theirs.id}


async def test_updated_after_filter_and_creator_from_jwt(http, session_factory) -> None:
    async with http("3", "ACCOUNTANT") as accountant:
        created = (await accountant.post("/ai/tax/scan", json={"scope": "full"})).json()
    async with session_factory() as session:
        job = await session.get(AIJob, created["job_id"])
        assert job.created_by == 3
        stamp = job.updated_at
    async with http("3", "ACCOUNTANT") as accountant:
        before = (await accountant.get("/ai/jobs", params={"updated_after": (stamp - timedelta(seconds=1)).isoformat()}))
        after = (await accountant.get("/ai/jobs", params={"updated_after": (stamp + timedelta(seconds=1)).isoformat()}))
    assert created["job_id"] in [j["job_id"] for j in before.json()["items"]]
    assert created["job_id"] not in [j["job_id"] for j in after.json()["items"]]
    assert datetime.fromisoformat(before.json()["items"][0]["updated_at"]).tzinfo is not None
    assert stamp <= datetime.now(UTC)
```

Kiểm tên dependency Redis bằng `rg -n "def redis_dependency" app`. Nếu nó nằm ở module khác `app.infrastructure.messaging.redis` thì sửa import cho đúng.

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_jobs_api.py -q`
Expected: FAIL, `TypeError: create_job() got an unexpected keyword argument 'created_by'`

- [ ] **Step 3: Cài đặt `jobs.py`**

Trong `app/infrastructure/messaging/jobs.py`:
- Thêm `"created_by": job.created_by,` và `"updated_at": job.updated_at,` vào `job_payload` (sau `trace_id`).
- `create_job` nhận thêm `created_by: int | None = None` và truyền `created_by=created_by` vào `AIJob(...)`.
- `claim_job`: dòng `.values(...)` đổi thành `.values(status="running", started_at=datetime.now(UTC), updated_at=datetime.now(UTC))`.
- `finish_job`: thêm `job.updated_at = job.finished_at` ngay sau dòng gán `finished_at`.
- Trong nhánh lỗi Redis của `create_job`: thêm `job.updated_at = job.finished_at` sau dòng gán `finished_at`.
- Thêm cuối file:

```python
def can_see(job: AIJob, owner: int | None, see_all: bool) -> bool:
    return see_all or job.created_by == owner


async def list_jobs(
    session: AsyncSession,
    *,
    owner: int | None,
    see_all: bool,
    status: str | None = None,
    job_type: str | None = None,
    updated_after: datetime | None = None,
    offset: int = 0,
    limit: int = 50,
) -> list[AIJob]:
    stmt = select(AIJob)
    if not see_all:
        stmt = stmt.where(AIJob.created_by == owner if owner is not None else AIJob.created_by.is_(None))
    if status:
        stmt = stmt.where(AIJob.status == status)
    if job_type:
        stmt = stmt.where(AIJob.job_type == job_type)
    if updated_after:
        stmt = stmt.where(AIJob.updated_at > updated_after)
    # Oldest change first so a poller can resume from the last updated_at it saw.
    return list(await session.scalars(stmt.order_by(AIJob.updated_at, AIJob.id).offset(offset).limit(limit)))
```

- [ ] **Step 4: Truyền `created_by` từ JWT qua các lớp**

`app/shared/ports.py`: `async def enqueue(self, job_type: str, scope: dict, created_by: int | None = None) -> str: ...`

`job_queue.py`:

```python
    async def enqueue(self, job_type: str, scope: dict, created_by: int | None = None) -> str:
        return (await create_job(self.session, self.redis, job_type, scope, created_by=created_by)).id
```

`ingestion/ports.py:45`: `async def register(self, document_id: str, metadata: dict, replaces: list[str], created_by: int | None = None) -> dict: ...`

`ingestion/service.py`:

```python
    async def register(self, document_id: str | None, metadata: dict, replaces: list[str],
                       created_by: int | None = None) -> dict:
        check_file_type(metadata["minio_key"])
        return await self.registry.register(document_id or str(uuid4()), metadata, replaces, created_by)

    async def upload(self, filename: str, content: bytes, metadata: dict, created_by: int | None = None) -> dict:
        filename = PurePosixPath(filename).name
        check_file_type(filename)
        key = f"legal/{uuid4()}/{filename}"
        await self.storage.put(key, content)
        return await self.register(None, {**metadata, "minio_key": key}, [], created_by)
```

`document_registry.py`:
- `async def register(self, document_id, metadata, replaces, created_by=None) -> dict:`
- Trong lời gọi `create_job(...)` thêm `created_by=created_by`.

`ingestion/api.py`: hai route ghi thêm tham số `principal: Principal = Depends(require_internal_jwt)` (import từ `app.auth`).
- `ingest_document`:
  - metadata là `{**request.model_dump(exclude={"document_id", "replaces"}), "uploaded_by": principal.user_ref}`, để người upload lấy từ JWT chứ không tin body.
  - Truyền `created_by=principal.user_ref`.
- `upload_document`: gọi `service.upload(filename, content, {**request.model_dump(exclude={"document_id", "replaces", "minio_key"}), "uploaded_by": principal.user_ref}, created_by=principal.user_ref)`.

`tax_alert/api.py` (`scan_tax`) và `forecasting/api.py` (`run_forecast`):
- Thêm `principal: Principal = Depends(require_internal_jwt)`.
- Gọi `queue.enqueue("<type>", dict(payload), created_by=principal.user_ref)`.

- [ ] **Step 5: Route jobs**

`app/entrypoints/jobs.py` (thay toàn file):

```python
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import Principal, allowed, require_internal_jwt, require_policy
from app.config import Settings, get_settings
from app.infrastructure.messaging.jobs import can_see, get_job_or_404, job_payload, list_jobs
from app.infrastructure.persistence.database import get_session
from app.shared.errors import NotFound

router = APIRouter(prefix="/ai/jobs", tags=["jobs"], dependencies=[Depends(require_policy("jobs"))])


@router.get("")
async def list_job_page(
    status: Literal["queued", "running", "done", "partial_failed", "failed"] | None = None,
    job_type: str | None = None,
    updated_after: datetime | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> dict:
    jobs = await list_jobs(
        session, owner=principal.user_ref, see_all=allowed(principal, "jobs_all", settings), status=status,
        job_type=job_type, updated_after=updated_after, offset=(page - 1) * size, limit=size,
    )
    return {"items": [job_payload(job) for job in jobs], "page": page, "size": size}


@router.get("/{job_id}")
async def get_job(
    job_id: UUID,
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> dict:
    job = await get_job_or_404(session, str(job_id))
    if not can_see(job, principal.user_ref, allowed(principal, "jobs_all", settings)):
        raise NotFound("Job not found")  # do not reveal other users' jobs
    return job_payload(job)
```

`tests/unit/test_route_policies.py`: thêm `("GET", "/ai/jobs"): "jobs",` vào `EXPECTED`.

- [ ] **Step 6: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit -q`
Expected: PASS

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_jobs_api.py tests/integration/test_api_flow.py -q`
Expected: PASS. `test_api_flow` dùng token `OWNER` nên vẫn xem được job của mình.

- [ ] **Step 7: Checkpoint.** Không commit. Ghi 11 file app và 2 file test vào danh sách bàn giao.

---

### Task 10: Envelope callback, retry nền, `CALLBACK_FAILED`

**Files:**
- Modify: `app/workers/callbacks.py` (thay toàn file)
- Modify: `app/workers/consumer.py:17,91-96` (thêm `schedule_callback`, `deliver_job_event`)
- Modify: `tests/integration/test_api_flow.py:59-69` (monkeypatch `schedule_callback` thay cho `notify_backend`)
- Create: `tests/unit/test_callbacks.py`
- Modify: `tests/integration/test_jobs_api.py` (thêm test `CALLBACK_FAILED`)

**Interfaces:**
- Consumes: `AIJob.created_by` (Task 4); `settings.callback_jwt_secret`, `settings.callback_retry_delays` (Task 2).
- Produces:
  - `callback_token(settings=None) -> str`
  - `build_event(event_type: str, payload: dict, trace_id: str | None = None) -> dict`
  - `job_event(job: AIJob) -> dict`
  - `deliver_event(event: dict, *, settings=None, sleep=asyncio.sleep, transport=None) -> bool`
  - `consumer.schedule_callback(job) -> asyncio.Task`
  - `consumer.deliver_job_event(event, job_id) -> None`
  - Spec kho luật dùng lại `build_event("legal.corpus_changed", {"payload": {...}})` và `deliver_event`.

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_callbacks.py`:

```python
"""Callback envelope, signing and retry schedule (spec 6.2)."""

from types import SimpleNamespace

import httpx
import jwt

from app.config import Settings
from app.workers.callbacks import build_event, callback_token, deliver_event, job_event

SECRET = "unit-secret-0123456789abcdef0123456789"
CALLBACK_SECRET = "callback-secret-0123456789abcdef01234567"


def settings(**overrides) -> Settings:
    return Settings(_env_file=None, internal_jwt_secret=SECRET, spring_boot_callback_url="http://java/cb", **overrides)


def test_job_event_has_every_envelope_field():
    job = SimpleNamespace(id="j1", job_type="document_ingestion", status="done", result_summary={"a": 1},
                          errors=[], created_by=12, trace_id="t1")
    event = job_event(job)
    assert set(event) == {"event_id", "event_type", "job_id", "job_type", "status", "result", "errors",
                          "created_by", "trace_id", "occurred_at"}
    assert event["event_type"] == "job.finished" and event["occurred_at"].endswith("Z")
    assert build_event("x", {})["event_id"] != build_event("x", {})["event_id"]


def test_token_uses_callback_secret_when_set():
    token = callback_token(settings(callback_jwt_secret=CALLBACK_SECRET))
    claims = jwt.decode(token, CALLBACK_SECRET, algorithms=["HS256"], audience="spring-boot")
    assert claims["iss"] == "ai-service" and claims["sub"] == "ai-worker"
    assert claims["exp"] - claims["iat"] == 300
    jwt.decode(callback_token(settings()), SECRET, algorithms=["HS256"], audience="spring-boot")


async def test_retries_keep_event_id_resign_token_and_follow_the_schedule():
    seen, sleeps = [], []
    statuses = iter([500, 503, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(next(statuses))

    async def sleep(seconds):
        sleeps.append(seconds)

    event = build_event("job.finished", {"job_id": "j1"}, "t1")
    ok = await deliver_event(event, settings=settings(), sleep=sleep, transport=httpx.MockTransport(handler))
    assert ok is True and sleeps == [10, 20]
    bodies = [httpx.Response(200, content=r.content).json() for r in seen]
    assert {b["event_id"] for b in bodies} == {event["event_id"]}
    assert all(r.headers["X-Event-Id"] == event["event_id"] for r in seen)
    assert len(seen) == 3  # each attempt signs a fresh JWT (Review Focus 5)


async def test_gives_up_after_six_retries():
    sleeps = []

    async def sleep(seconds):
        sleeps.append(seconds)

    transport = httpx.MockTransport(lambda request: httpx.Response(500))
    ok = await deliver_event(build_event("job.finished", {}), settings=settings(), sleep=sleep, transport=transport)
    assert ok is False and sleeps == [10, 20, 40, 80, 160, 300] and sum(sleeps) == 610
```

Để kiểm "ký token mới mỗi lần thử", thêm test monkeypatch đếm số lần gọi:

```python
async def test_each_attempt_calls_callback_token(monkeypatch):
    import app.workers.callbacks as callbacks

    calls = []
    monkeypatch.setattr(callbacks, "callback_token", lambda s=None: calls.append(1) or "tok")
    statuses = iter([500, 200])
    transport = httpx.MockTransport(lambda request: httpx.Response(next(statuses)))

    async def sleep(seconds):
        return None

    await callbacks.deliver_event(build_event("x", {}), settings=settings(), sleep=sleep, transport=transport)
    assert len(calls) == 2
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_callbacks.py -q`
Expected: FAIL, `ImportError: cannot import name 'build_event'`

- [ ] **Step 3: Cài đặt `callbacks.py`** (thay toàn file)

```python
"""Signed, at-least-once event delivery to Spring Boot (POST /internal/ai/callback, spec 6.2)."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import jwt

from app.config import Settings, get_settings

log = logging.getLogger(__name__)
CALLBACK_ISSUER = "ai-service"
CALLBACK_SUBJECT = "ai-worker"


def callback_token(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "iss": CALLBACK_ISSUER,
            "sub": CALLBACK_SUBJECT,
            "aud": settings.callback_jwt_audience,
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.callback_jwt_secret or settings.internal_jwt_secret,
        algorithm="HS256",
    )


def build_event(event_type: str, payload: dict, trace_id: str | None = None) -> dict:
    occurred_at = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {"event_id": str(uuid4()), "event_type": event_type, **payload, "trace_id": trace_id,
            "occurred_at": occurred_at}


def job_event(job) -> dict:
    return build_event(
        "job.finished",
        {
            "job_id": job.id,
            "job_type": job.job_type,
            "status": job.status,
            "result": job.result_summary or {},
            "errors": job.errors or [],
            "created_by": job.created_by,
        },
        job.trace_id,
    )


async def deliver_event(
    event: dict,
    *,
    settings: Settings | None = None,
    sleep=asyncio.sleep,
    transport: httpx.AsyncBaseTransport | None = None,
) -> bool:
    """POST the same event (same event_id) until a 2xx or the retry schedule runs out."""
    settings = settings or get_settings()
    delays = list(settings.callback_retry_delays)
    async with httpx.AsyncClient(timeout=10, transport=transport) as client:
        for attempt in range(len(delays) + 1):
            # A fresh token per attempt: the schedule (~10 minutes) outlives one 5-minute token.
            headers = {
                "Authorization": f"Bearer {callback_token(settings)}",
                "X-Trace-Id": event.get("trace_id") or "",
                "X-Event-Id": event["event_id"],
            }
            try:
                response = await client.post(settings.spring_boot_callback_url, json=event, headers=headers)
                response.raise_for_status()
                return True
            except httpx.HTTPError as exc:
                if attempt == len(delays):
                    log.warning("callback %s gave up after %d attempts: %s", event["event_id"], attempt + 1, exc)
                    return False
                await sleep(min(delays[attempt], 300))
    return False
```

- [ ] **Step 4: Cài đặt consumer**

`app/workers/consumer.py`:
- Dòng 17 đổi thành `from app.workers.callbacks import deliver_event, job_event`.
- Thêm sau `HANDLERS = ...`:

```python
_callback_tasks: set[asyncio.Task] = set()


async def deliver_job_event(event: dict, job_id: str) -> None:
    if await deliver_event(event):
        return
    async with get_session_factory()() as session:
        job = await session.get(AIJob, job_id)
        if job is not None:
            job.errors = [*(job.errors or []),
                          {"code": "CALLBACK_FAILED", "message": "Spring Boot callback failed after retries"}]
            job.updated_at = datetime.now(UTC)  # reconciliation polling picks the change up
            await session.commit()


def schedule_callback(job: AIJob) -> asyncio.Task:
    """Deliver in the background so a slow or down backend never blocks the worker loop."""
    task = asyncio.create_task(deliver_job_event(job_event(job), job.id))
    _callback_tasks.add(task)
    task.add_done_callback(_callback_tasks.discard)
    return task
```

- Trong `process_job`, thay khối từ `try:` gọi `notify_backend` tới `await session.commit()` (dòng 91–96) bằng:

```python
        schedule_callback(job)
```

`tests/integration/test_api_flow.py`: dòng 69 đổi thành `monkeypatch.setattr(consumer, "schedule_callback", lambda job: None)`. Hàm `no_callback` ở dòng 59–60 xóa nếu không còn dùng.

Thêm vào `tests/integration/test_jobs_api.py`:

```python
async def test_failed_delivery_appends_callback_failed(monkeypatch, http, session_factory) -> None:
    import app.workers.consumer as consumer

    async def never(event, **kwargs):
        return False

    monkeypatch.setattr(consumer, "deliver_event", never)
    monkeypatch.setattr(consumer, "get_session_factory", lambda: session_factory)
    async with session_factory() as session:
        job = await create_job(session, http.redis, "tax_scan", {}, created_by=3)
    await consumer.deliver_job_event(consumer.job_event(job), job.id)
    async with session_factory() as session:
        stored = await session.get(AIJob, job.id)
    assert stored.errors[-1]["code"] == "CALLBACK_FAILED" and stored.updated_at >= job.updated_at
```

- [ ] **Step 5: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_callbacks.py tests/unit/test_review_fixes.py -q`
Expected: PASS

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_jobs_api.py tests/integration/test_api_flow.py -q`
Expected: PASS

- [ ] **Step 6: Checkpoint.** Không commit. Ghi 2 file worker và 3 file test vào danh sách bàn giao.

---

### Task 11: Compose overlay và biến môi trường

**Files:**
- Create: `deploy/docker-compose.platform.yml`
- Modify: `.env.example` (thêm tên biến, không có giá trị thật)
- Create: `tests/unit/test_compose_overlay.py`

**Interfaces:**
- Consumes: tên service trong `../docker-compose.yml` của platform: `postgres`, `redis`, `minio`, `backend`. Plan chỉ đọc file đó, không sửa.

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_compose_overlay.py`:

```python
"""The platform overlay never publishes AI ports or inlines secrets (spec 7.1)."""

from pathlib import Path

import yaml

OVERLAY = Path(__file__).parents[2] / "deploy" / "docker-compose.platform.yml"
SECRET_WORDS = ("SECRET", "PASSWORD", "API_KEY", "ACCESS_KEY", "SECRET_KEY")


def services() -> dict:
    return yaml.safe_load(OVERLAY.read_text(encoding="utf-8"))["services"]


def test_overlay_services_and_internal_only_ports():
    svc = services()
    assert {"ai-postgres", "ai-service", "ai-worker", "backend"} <= set(svc)
    for name in ("ai-postgres", "ai-service", "ai-worker"):
        assert "ports" not in svc[name], name
    assert svc["ai-postgres"]["image"] == "pgvector/pgvector:pg16"
    assert svc["ai-worker"]["command"] == ["python", "-m", "app.workers.consumer"]
    assert svc["backend"]["environment"]["AI_BASE_URL"] == "http://ai-service:8000"


def test_ai_environment_points_at_platform_services_and_references_secrets():
    env = services()["ai-service"]["environment"]
    assert env["SPRING_BOOT_CALLBACK_URL"] == "http://backend:8080/internal/ai/callback"
    assert env["REDIS_URL"] == "redis://redis:6379/0" and env["MINIO_ENDPOINT"] == "minio:9000"
    assert "@postgres:5432/" in env["ERP_READ_DATABASE_URL"] and "@ai-postgres:5432/ai" in env["DATABASE_URL"]
    assert env["ALLOW_SERVICE_PRINCIPALS"] == "false"
    for key, value in env.items():
        if any(word in key for word in SECRET_WORDS) or "_URL" in key and "@" in str(value):
            assert "${" in str(value), f"{key} must come from the environment"
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_compose_overlay.py -q`
Expected: FAIL, `FileNotFoundError`

- [ ] **Step 3: Viết overlay**

`deploy/docker-compose.platform.yml`:

```yaml
# Run the AI service next to the platform stack (spec 7.1), from the repository root:
#   docker compose -f docker-compose.yml -f AI_service/deploy/docker-compose.platform.yml up
# AI ports stay inside the compose network; the platform backend is the only caller.
x-ai-environment: &ai-environment
  APP_ENV: ${AI_APP_ENV:-production}
  INTERNAL_JWT_SECRET: ${AI_INTERNAL_JWT_SECRET:?set AI_INTERNAL_JWT_SECRET}
  CALLBACK_JWT_SECRET: ${AI_CALLBACK_JWT_SECRET:-}
  DATABASE_URL: postgresql+asyncpg://ai_service:${AI_POSTGRES_PASSWORD:?set AI_POSTGRES_PASSWORD}@ai-postgres:5432/ai
  ERP_READ_DATABASE_URL: postgresql+asyncpg://ai_reader:${AI_READER_PASSWORD:?set AI_READER_PASSWORD}@postgres:5432/${POSTGRES_DB}
  REDIS_URL: redis://redis:6379/0
  JOBS_STREAM: ai:jobs
  EVENTS_STREAM: ai:events
  MINIO_ENDPOINT: minio:9000
  MINIO_ACCESS_KEY: ${MINIO_ROOT_USER}
  MINIO_SECRET_KEY: ${MINIO_ROOT_PASSWORD}
  MINIO_BUCKET: legal-docs
  SPRING_BOOT_CALLBACK_URL: http://backend:8080/internal/ai/callback
  ALLOW_SERVICE_PRINCIPALS: "false"
  OPENROUTER_API_KEY: ${OPENROUTER_API_KEY:-}

services:
  ai-postgres:
    image: pgvector/pgvector:pg16
    restart: unless-stopped
    environment:
      POSTGRES_DB: ai
      POSTGRES_USER: ai_service
      POSTGRES_PASSWORD: ${AI_POSTGRES_PASSWORD:?set AI_POSTGRES_PASSWORD}
    volumes:
      - ai_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ai_service -d ai"]
      interval: 5s
      timeout: 3s
      retries: 10

  ai-service:
    build:
      context: ./AI_service
    restart: unless-stopped
    depends_on:
      ai-postgres:
        condition: service_healthy
      postgres:
        condition: service_healthy
      redis:
        condition: service_started
      minio:
        condition: service_started
    environment: *ai-environment
    expose:
      - "8000"
    volumes:
      - ai_models:/models

  ai-worker:
    build:
      context: ./AI_service
    restart: unless-stopped
    command: ["python", "-m", "app.workers.consumer"]
    depends_on:
      ai-postgres:
        condition: service_healthy
      redis:
        condition: service_started
    environment: *ai-environment
    volumes:
      - ai_models:/models

  backend:
    environment:
      AI_BASE_URL: http://ai-service:8000
      INTERNAL_JWT_SECRET: ${AI_INTERNAL_JWT_SECRET:?set AI_INTERNAL_JWT_SECRET}
      CALLBACK_JWT_SECRET: ${AI_CALLBACK_JWT_SECRET:-}

volumes:
  ai_pgdata:
  ai_models:
```

`.env.example`: thêm khối sau, chỉ ghi tên biến và mô tả:

```
# Role policy override, JSON group -> roles (defaults: app/auth.py DEFAULT_ROLE_POLICY)
# AI_ROLE_POLICY={"forecast":["WAREHOUSE_STAFF","ACCOUNTANT","OWNER"]}
# Service principals (non-numeric JWT sub): default on only in development
# ALLOW_SERVICE_PRINCIPALS=false
# Separate secret for callback JWTs; falls back to INTERNAL_JWT_SECRET
# CALLBACK_JWT_SECRET=
# CALLBACK_RETRY_DELAYS=[10,20,40,80,160,300]
# CHAT_IDEMPOTENCY_TTL_HOURS=24
# CHAT_SESSION_LOCK_MARGIN_SECONDS=15
```

- [ ] **Step 4: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_compose_overlay.py -q`
Expected: PASS

Nếu máy có Docker, chạy thêm từ thư mục `final_project_ptit`. Lệnh này chỉ đọc cấu hình, không khởi động container:
`$env:AI_INTERNAL_JWT_SECRET='x'*32; $env:AI_POSTGRES_PASSWORD='x'; $env:AI_READER_PASSWORD='x'; docker compose -f docker-compose.yml -f AI_service/deploy/docker-compose.platform.yml config --quiet`
Expected: exit 0. Không in kết quả `config` vào báo cáo vì nó chứa giá trị môi trường.

- [ ] **Step 5: Checkpoint.** Không commit. Ghi 2 file deploy/env và 1 file test vào danh sách bàn giao.

---

### Task 12: OpenAPI và tài liệu bàn giao cho nhóm platform

**Files:**
- Create: `scripts/export_openapi.py`
- Create: `docs/integration/openapi.json` (sinh bằng script)
- Create: `docs/integration/PLATFORM_INTEGRATION.md`
- Create: `tests/unit/test_openapi_contract.py`

**Interfaces:**
- Consumes: mọi route sau Task 1–10.
- Produces: `render() -> str`, `OUTPUT: Path`, `main(argv) -> int` (`--check` trả 1 khi lệch).

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_openapi_contract.py`:

```python
"""docs/integration/openapi.json must match the running app (spec 8)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "export_openapi.py"


def load():
    spec = importlib.util.spec_from_file_location("export_openapi", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_openapi_matches_app():
    module = load()
    assert module.OUTPUT.exists(), "run: python scripts/export_openapi.py"
    assert module.OUTPUT.read_text(encoding="utf-8") == module.render()


def test_contract_lists_the_new_endpoints():
    paths = __import__("json").loads(load().render())["paths"]
    assert {"/ai/chat/sessions", "/ai/chat/review-queue", "/ai/jobs"} <= set(paths)
    review = paths["/ai/chat/{session_id}/expert-review"]["post"]
    assert "reviewer_id" not in str(review)
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_openapi_contract.py -q`
Expected: FAIL, `FileNotFoundError` cho script.

- [ ] **Step 3: Viết script và sinh file**

`scripts/export_openapi.py`:

```python
"""Write docs/integration/openapi.json from the FastAPI app; --check exits 1 when it is stale.

No network and no model calls: building the schema only imports the routes.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "integration" / "openapi.json"


def render() -> str:
    sys.path.insert(0, str(ROOT))
    from app.main import app

    schema = app.openapi()
    # APP_NAME comes from the local .env; keep the contract identical on every machine.
    schema["info"] = {"title": "SmallBiz AI Service", "version": app.version}
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    text = render()
    if "--check" in args:
        return 0 if OUTPUT.exists() and OUTPUT.read_text(encoding="utf-8") == text else 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Run: `.\.venv\Scripts\python.exe scripts/export_openapi.py`
Expected: tạo `docs/integration/openapi.json`. Mở file kiểm không có secret, chỉ có path và schema.

- [ ] **Step 4: Viết `docs/integration/PLATFORM_INTEGRATION.md`**

Viết tiếng Việt, đủ các mục dưới đây. Mỗi mục lấy số liệu đúng từ spec và code vừa làm.

1. **Kiến trúc:** FE → Java `/api/ai/**` → AI `http://ai-service:8000/ai/**`. AI → Java `/internal/ai/callback`.
2. **Ký JWT phía Java** (mẫu jjwt 0.12):

```java
String token = Jwts.builder()
    .issuer("spring-boot")
    .subject(String.valueOf(user.getId()))
    .claim("roles", user.getRoles().stream().map(Role::getCode).toList())
    .issuedAt(Date.from(now))
    .expiration(Date.from(now.plusSeconds(300)))
    .signWith(Keys.hmacShaKeyFor(internalJwtSecret.getBytes(StandardCharsets.UTF_8)), Jwts.SIG.HS256)
    .compact();
```

   Ký mới mỗi request. Không chuyển tiếp access token của FE. `roles` là **mảng**, không phải chuỗi.
3. **Bảng endpoint:** method, path, nhóm policy, role mặc định, timeout. Chép từ `EXPECTED` trong `tests/unit/test_route_policies.py` và bảng 3.4. Chat: connect 5 giây, read 65 giây, không tự retry. Các route khác: read 15 giây.
4. **Chat:**
   - FE sinh `Idempotency-Key` (UUID) mỗi lần bấm gửi; Java chuyển nguyên header.
   - Bảng mã 409/422: `session_busy`, `request_in_progress`, `idempotency_key_reused`.
   - Bảng `status` → hiển thị (spec 4.2).
   - Picker sản phẩm qua `product_resolution`.
   - Thay đổi phá vỡ: `expert-review` không nhận `reviewer_id` nữa.
5. **Proxy multipart** `POST /ai/documents/upload`: chuyển nguyên `multipart/form-data`, giới hạn kích thước do Java đặt.
6. **Body lỗi** `{"code","detail"}` và danh sách mã (spec 5).
7. **Callback:**
   - Envelope JSON mẫu (spec 6.2).
   - Kiểm chữ ký, `iss=ai-service`, `aud=spring-boot`, `exp`.
   - Lưu `event_id` đã xử lý (bảng unique), trả 2xx trong 10 giây.
   - Lịch retry 10/20/40/80/160/300 giây.
   - Endpoint chỉ mở trong mạng docker.
8. **Đối soát:**
   - `GET /ai/jobs?updated_after=<mốc>&page=` theo chu kỳ 1–5 phút, sắp theo `updated_at` tăng dần.
   - **Ký bằng `sub` của một tài khoản `OWNER`** (thấy mọi job) hoặc của người tạo job. Tài khoản dịch vụ bị tắt ngoài development.
   - Job có `errors[].code == "CALLBACK_FAILED"` nghĩa là Java chưa nhận callback.
9. **Compose:**
   - Lệnh overlay và biến bắt buộc: `AI_INTERNAL_JWT_SECRET`, `AI_POSTGRES_PASSWORD`, `AI_READER_PASSWORD`.
   - Khởi tạo schema: `docker compose ... run --rm ai-service alembic upgrade head` (DB `ai-postgres` mới, trống).
   - Tải sẵn model vào volume `ai_models` vì `LOCAL_EMBEDDING_FILES_ONLY=true`.
   - Chuyển dữ liệu `ai` hiện có là bước riêng, cần người phụ trách AI đồng ý.
10. **Checklist platform:** 5 mục ở spec 8, kèm cột "Người làm" và "Xác minh bằng".
11. **OpenAPI:** `docs/integration/openapi.json`. Sinh lại bằng `python scripts/export_openapi.py`. Nhóm platform tự chép sang `api-specs/`.

- [ ] **Step 5: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_openapi_contract.py -q`
Expected: PASS

- [ ] **Step 6: Checkpoint.** Không commit. Ghi script, `openapi.json`, tài liệu và test vào danh sách bàn giao. Nếu sau này đổi route, phải chạy lại script.

---

### Task 13: Giả lập Java và luồng end-to-end trong tiến trình

**Files:**
- Create: `scripts/simulate_platform.py` (chạy với service dev đang chạy, chỉ endpoint miễn phí)
- Create: `tests/integration/test_platform_flow.py` (toàn luồng trong tiến trình, workflow giả)

**Interfaces:**
- Consumes: mọi endpoint ở Task 1–10; `create_internal_token`; `consumer.process_job`, `consumer.job_event`.

**Chỗ khác spec:** spec mục 10 muốn script chạy cả chat bằng pipeline mock. Với service thật, chat luôn gọi model trả phí. Vì vậy:
- Script **không gửi chat**.
- Luồng chat → duyệt → job → callback được kiểm bằng test integration trong tiến trình, workflow giả, không tốn tiền.

- [ ] **Step 1: Viết test luồng end-to-end (hỏng nếu còn task nào chưa xong)**

`tests/integration/test_platform_flow.py`:

```python
"""What the Java proxy will do, end to end, with sample role JWTs; no paid model calls."""

from functools import partial

import httpx
import pytest
from fakeredis import aioredis as fakeredis_aio

import app.workers.consumer as consumer
from app.auth import create_internal_token
from app.bootstrap import get_chat_service, get_idempotency_store
from app.config import get_settings
from app.infrastructure.messaging.redis import redis_dependency
from app.infrastructure.persistence.chat_uow import SqlAlchemyChatUnitOfWork
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.idempotency_store import SqlAlchemyIdempotencyStore
from app.main import app
from app.modules.tax_qa.application.service import ChatService

pytestmark = pytest.mark.integration
KETOAN01, TRUONG_LUAT, NHANKIEN = 3, 5, 1


@pytest.fixture
async def platform(session_factory, monkeypatch):
    calls = {"workflow": 0}
    events = []
    redis = fakeredis_aio.FakeRedis(decode_responses=True)

    async def workflow(request, trace):
        calls["workflow"] += 1
        return {"answer": "Cần chuyên gia xác nhận.", "needs_expert": True, "confidence": 0.4,
                "intent": "tax_question", "trace_id": trace.trace_id, "status": "answered"}

    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_chat_service] = lambda: ChatService(
        partial(SqlAlchemyChatUnitOfWork, session_factory), workflow, 4
    )
    app.dependency_overrides[get_idempotency_store] = lambda: SqlAlchemyIdempotencyStore(session_factory)
    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[redis_dependency] = lambda: redis
    monkeypatch.setattr(consumer, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(consumer, "schedule_callback", lambda job: events.append(consumer.job_event(job)))

    def as_user(sub: int, *roles: str) -> httpx.AsyncClient:
        token = create_internal_token(get_settings(), user_id=str(sub), roles=list(roles))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"})

    yield as_user, calls, events
    app.dependency_overrides.clear()


async def test_java_proxy_flow(platform) -> None:
    as_user, calls, events = platform
    body = {"session_id": "sim-1", "question": "Doanh nghiệp tôi nộp TNDN bao nhiêu?"}
    async with as_user(KETOAN01, "ACCOUNTANT") as ketoan:
        first = await ketoan.post("/ai/chat", json=body, headers={"Idempotency-Key": "send-1"})
        replay = await ketoan.post("/ai/chat", json=body, headers={"Idempotency-Key": "send-1"})
        assert first.status_code == replay.status_code == 200 and first.json() == replay.json()
        assert calls["workflow"] == 1  # Idempotency: no second pipeline run, no second charge
        assert [s["id"] for s in (await ketoan.get("/ai/chat/sessions")).json()["items"]] == ["sim-1"]
        assert (await ketoan.get("/ai/admin/usage")).status_code == 403
        job = (await ketoan.post("/ai/tax/scan", json={"scope": "full"})).json()
    async with as_user(TRUONG_LUAT, "TAX_REVIEWER") as reviewer:
        queue = (await reviewer.get("/ai/chat/review-queue")).json()["items"]
        assert any(i["message_id"] == first.json()["message_id"] for i in queue)
        approved = await reviewer.post(
            "/ai/chat/sim-1/expert-review", json={"message_id": first.json()["message_id"], "approved": True}
        )
        assert approved.status_code == 200, approved.text
        assert (await reviewer.get(f"/ai/jobs/{job['job_id']}")).status_code == 404
    assert await consumer.process_job(job["job_id"]) is True
    assert events and events[0]["job_id"] == job["job_id"] and events[0]["created_by"] == KETOAN01
    assert events[0]["status"] == "failed" and events[0]["errors"][0]["code"] == "HANDLER_NOT_IMPLEMENTED"
    async with as_user(NHANKIEN, "OWNER") as owner:
        assert (await owner.get("/ai/admin/usage")).status_code == 200
        assert job["job_id"] in [j["job_id"] for j in (await owner.get("/ai/jobs")).json()["items"]]
```

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_platform_flow.py -q`
Expected: PASS nếu Task 1–10 đã xong. Nếu FAIL thì quay lại task sở hữu phần hỏng. Không sửa test cho khớp lỗi.

- [ ] **Step 2: Viết script giả lập với service thật**

`scripts/simulate_platform.py`:

```python
"""Act as the Java proxy against a running AI service, using only free endpoints (no chat, no LLM).

    python scripts/simulate_platform.py --base-url http://localhost:8000 --callback-port 18080

To check callbacks, start the worker with SPRING_BOOT_CALLBACK_URL=http://localhost:18080/internal/ai/callback.
Signs JWTs with INTERNAL_JWT_SECRET from the local settings and never prints them.
"""

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import create_internal_token  # noqa: E402
from app.config import get_settings  # noqa: E402

EVENTS: list[dict] = []


class CallbackHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        EVENTS.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        return


def client(base: str, sub: str, *roles: str) -> httpx.Client:
    token = create_internal_token(get_settings(), user_id=sub, roles=list(roles))
    return httpx.Client(base_url=base, headers={"Authorization": f"Bearer {token}"}, timeout=15)


def expect(label: str, response: httpx.Response, status: int, failures: list[str]) -> httpx.Response:
    ok = response.status_code == status
    print(f"{'OK ' if ok else 'FAIL'} {label}: {response.status_code} (expected {status})")
    if not ok:
        failures.append(label)
    return response


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--callback-port", type=int, default=0, help="0 disables the fake callback server")
    parser.add_argument("--accountant", default="3")
    parser.add_argument("--reviewer", default="5")
    parser.add_argument("--owner", default="1")
    parser.add_argument("--wait", type=float, default=30.0, help="seconds to wait for the job to finish")
    args = parser.parse_args()
    if args.callback_port:
        server = HTTPServer(("127.0.0.1", args.callback_port), CallbackHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    failures: list[str] = []
    base = args.base_url
    with httpx.Client(base_url=base, timeout=15) as anonymous:
        expect("no token -> 401", anonymous.get("/ai/chat/sessions"), 401, failures)
    with client(base, args.accountant, "ACCOUNTANT") as ketoan:
        expect("accountant sessions", ketoan.get("/ai/chat/sessions"), 200, failures)
        expect("accountant review-queue -> 403", ketoan.get("/ai/chat/review-queue"), 403, failures)
        expect("accountant usage -> 403", ketoan.get("/ai/admin/usage"), 403, failures)
        expect("accountant chat without key -> 422",
               ketoan.post("/ai/chat", json={"session_id": "sim", "question": "?"}), 422, failures)
        job = expect("accountant tax scan", ketoan.post("/ai/tax/scan", json={"scope": "full"}), 200, failures)
        job_id = job.json().get("job_id") if job.status_code == 200 else None
        deadline = time.monotonic() + args.wait
        status = None
        while job_id and time.monotonic() < deadline:
            status = ketoan.get(f"/ai/jobs/{job_id}").json().get("status")
            if status in {"done", "partial_failed", "failed"}:
                break
            time.sleep(1)
        print(f"job {job_id}: {status} (tax_scan has no handler yet, so 'failed' is expected)")
        listed = ketoan.get("/ai/jobs").json().get("items", [])
        if job_id and job_id not in [j["job_id"] for j in listed]:
            failures.append("job missing from GET /ai/jobs")
    with client(base, args.reviewer, "TAX_REVIEWER") as reviewer:
        expect("reviewer review-queue", reviewer.get("/ai/chat/review-queue"), 200, failures)
        if job_id:
            expect("reviewer cannot see accountant job -> 404", reviewer.get(f"/ai/jobs/{job_id}"), 404, failures)
    with client(base, args.owner, "OWNER") as owner:
        expect("owner usage", owner.get("/ai/admin/usage"), 200, failures)
    if args.callback_port:
        time.sleep(2)
        hit = [e for e in EVENTS if e.get("job_id") == job_id]
        print(f"callback events for job: {len(hit)}")
        if job_id and not hit:
            failures.append("no callback received (is the worker pointed at the fake server?)")
        elif hit and not hit[0].get("event_id"):
            failures.append("callback without event_id")
    print("FAILURES:", failures or "none")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 3: Kiểm script ở mức tĩnh**

Run: `.\.venv\Scripts\python.exe -m ruff check scripts/simulate_platform.py scripts/export_openapi.py`
Expected: no errors.

Chỉ chạy script với service dev **khi người dùng đồng ý khởi động service/worker**. Script không gọi model, nhưng cần service và worker đang chạy. Nếu chưa chạy thì ghi "chưa chạy với service thật" ở Task 14.

- [ ] **Step 4: Checkpoint.** Không commit. Ghi script và test vào danh sách bàn giao.

---

### Task 14: Hồi quy, cập nhật tài liệu dự án, bàn giao commit

**Files:**
- Modify: `docs/CLAUDE_HANDOFF_20261028.md` (mục trạng thái: đã có phân quyền role, idempotency, migration 0007 chưa áp lên DB `ai`)
- Modify: `PROJECT_SYNC.md` (nếu có mục API/migration)
- Modify: `C:\Đồ_án\Tailieu\Báo cáo.md` (một mục ngắn: quyết định tích hợp, ma trận role, không tốn chi phí LLM)

- [ ] **Step 1: Chạy lệnh hồi quy trong handoff và lint**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit tests/integration/test_conversation_memory_storage.py tests/integration/test_conversation_chat.py tests/integration/test_product_chat.py tests/integration/test_product_task_memory.py -q --tb=short`
Expected: PASS hoặc skip có lý do (ERP chưa cấu hình). Ghi nguyên số pass/skip/fail.

Run lần lượt: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_api_flow.py tests/integration/test_jev_chat_api.py tests/integration/test_chat_platform_api.py tests/integration/test_jobs_api.py tests/integration/test_idempotency_store.py tests/integration/test_chat_session_lock.py tests/integration/test_platform_flow.py "tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database" -q --tb=short`
Expected: PASS

Run: `.\.venv\Scripts\python.exe -m ruff check .` và `.\.venv\Scripts\python.exe scripts/export_openapi.py --check`
Expected: không lỗi; exit 0.

- [ ] **Step 2: Cập nhật tài liệu dự án**

Ghi các ý sau:
- **Đã làm:** phân quyền theo `AI_ROLE_POLICY`; quyền sở hữu chat chặt; `Idempotency-Key`; khóa phiên; `GET /ai/chat/sessions`; `GET /ai/chat/review-queue`; `GET /ai/jobs`; envelope callback; compose overlay; OpenAPI.
- **Chưa làm và cần người dùng quyết:**
  1. Áp migration 0007 lên DB `ai` thật (lệnh `alembic upgrade head`).
  2. Chạy `scripts/simulate_platform.py` với service dev.
  3. Chuyển DB `ai` sang `ai-postgres`.
- **Thay đổi phá vỡ:**
  - `expert-review` bỏ `reviewer_id`.
  - Người dùng (sub số) gọi chat phải gửi `Idempotency-Key`.
  - Ngoài development, tài khoản dịch vụ bị tắt.
- **Chi phí LLM của feature:** 0 USD. Không có lần chạy model trả phí.

- [ ] **Step 3: Bàn giao cho người dùng commit tay**

In danh sách file đã tạo hoặc sửa từ các checkpoint, nhóm theo app / migration / test / docs. Gợi ý một commit cho cả feature (không có dòng ghi công AI):

```
feat(ai): platform integration contract — role policy, chat idempotency and session lock, review queue, job reconciliation, callback envelope

- AI_ROLE_POLICY with require_policy on every /ai route; service principals only in development
- strict chat session ownership with reviewer exception; expert-review takes the reviewer from JWT sub
- Idempotency-Key for POST /ai/chat, chat_sessions.locked_until session lock
- GET /ai/chat/sessions, GET /ai/chat/review-queue, GET /ai/jobs; ai_jobs.created_by/updated_at (migration 0007)
- callback envelope with event_id, background retry 10-300 s, CALLBACK_FAILED
- error bodies {"code","detail"}; compose overlay; openapi.json; PLATFORM_INTEGRATION.md
```

Lệnh gợi ý cho người dùng: tạo nhánh `feature/platform-integration` từ `dev` rồi `git add <từng đường dẫn>`. Không dùng `git add -A`.

- [ ] **Step 4: Checkpoint cuối.** Báo người dùng: kết quả test thật (số pass/skip/fail), những gì chưa chạy, và các bước cần họ cho phép.
