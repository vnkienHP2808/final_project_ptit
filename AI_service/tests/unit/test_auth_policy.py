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
        (user("WAREHOUSE_STAFF"), "tax", False),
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
        (user("WAREHOUSE_STAFF"), "product_import", True),
        (user("OWNER"), "product_import", True),
        (user("CASHIER"), "product_import", False),
        (Principal("ai-test-ui", ("OWNER",)), "product_import", False),
        (Principal("ai-test-ui", ("OWNER",)), "legal_write", False),
        (Principal("ai-test-ui", ("OWNER",)), "chat_review", False),
        (Principal("ai-test-ui"), "chat", True),
    ],
)
def test_default_role_matrix(principal, group, expected):
    assert allowed(principal, group, make_settings()) is expected


def test_role_policy_override_replaces_only_named_groups():
    settings = make_settings(ai_role_policy={"tax": ["OWNER"]})
    assert allowed(user("ACCOUNTANT"), "tax", settings) is False
    assert allowed(user("ADMIN"), "legal_read", settings) is True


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


def test_validate_role_policy_rejects_unknown_group_keys():
    from app.auth import validate_role_policy

    validate_role_policy(make_settings(ai_role_policy={"tax": ["OWNER"]}))
    validate_role_policy(make_settings())
    with pytest.raises(ValueError, match="forcast"):
        validate_role_policy(make_settings(ai_role_policy={"forcast": ["OWNER"], "tax": ["OWNER"]}))
