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
    "jobs": ("*",),
    "jobs_all": ("OWNER",),
    "admin_usage": ("OWNER",),
    "actions": ("*",),  # spec 2026-11-21-agent-confirmed-actions: the kind's roles are checked by the store
    "product_import": ("OWNER", "WAREHOUSE_STAFF"),  # spec 2026-11-27-product-import §10: Java calls as the user
}
USER_ONLY_GROUPS = frozenset({"chat_review", "legal_write", "actions", "product_import"})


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


def validate_role_policy(settings: Settings) -> None:
    """Fail fast on AI_ROLE_POLICY group keys that do not exist (typos would be silently ignored)."""
    unknown = sorted(set(settings.ai_role_policy) - set(DEFAULT_ROLE_POLICY))
    if unknown:
        raise ValueError(f"Unknown AI_ROLE_POLICY groups: {', '.join(unknown)}")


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
