"""Internal JWT between Spring Boot and the AI Service (HS256, shared secret)."""

import time
from dataclasses import dataclass, field

import jwt
from fastapi import Depends, HTTPException, Request, status

from app.config import Settings, get_settings


@dataclass(frozen=True)
class Principal:
    user_id: str
    roles: tuple[str, ...] = field(default_factory=tuple)

    @property
    def user_ref(self) -> int | None:
        """Spring Boot's users.id (BIGINT) when `sub` is numeric; None for service tokens such as "ai-service"."""
        return int(self.user_id) if self.user_id.isascii() and self.user_id.isdigit() else None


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
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token expired") from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc
    return Principal(user_id=str(claims["sub"]), roles=tuple(claims.get("roles") or []))


async def require_internal_jwt(request: Request, settings: Settings = Depends(get_settings)) -> Principal:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    return decode_internal_token(token, settings)
