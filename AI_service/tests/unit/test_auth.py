import time

import jwt
import pytest

from app.auth import create_internal_token, decode_internal_token
from app.config import Settings
from app.shared.errors import Unauthorized


def make_settings() -> Settings:
    return Settings(
        internal_jwt_secret="unit-secret-0123456789abcdef0123456789",
        internal_jwt_issuer="spring-boot",
        internal_jwt_ttl_seconds=60,
    )


def test_valid_token_round_trips_principal() -> None:
    settings = make_settings()
    token = create_internal_token(settings, user_id="42", roles=["ACCOUNTANT"])
    principal = decode_internal_token(token, settings)
    assert principal.user_id == "42"
    assert principal.roles == ("ACCOUNTANT",)


def test_numeric_subject_is_exposed_as_user_ref() -> None:
    """Spring Boot signs `sub` = users.id (BIGINT); AI tables store it as a BIGINT reference."""
    settings = make_settings()
    principal = decode_internal_token(create_internal_token(settings, user_id="42"), settings)
    assert principal.user_ref == 42


def test_non_numeric_subject_has_no_user_ref() -> None:
    settings = make_settings()
    principal = decode_internal_token(create_internal_token(settings, user_id="ai-service"), settings)
    assert principal.user_ref is None


def test_expired_token_is_rejected() -> None:
    settings = make_settings()
    now = int(time.time())
    token = jwt.encode(
        {"iss": "spring-boot", "sub": "1", "iat": now - 120, "exp": now - 60},
        settings.internal_jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(Unauthorized) as exc:
        decode_internal_token(token, settings)
    assert exc.value.code == "token_expired"


def test_wrong_signature_is_rejected() -> None:
    settings = make_settings()
    token = create_internal_token(Settings(internal_jwt_secret="other-secret-0123456789abcdef012345678"), user_id="1")
    with pytest.raises(Unauthorized) as exc:
        decode_internal_token(token, settings)
    assert exc.value.code == "invalid_token"


def test_wrong_issuer_is_rejected() -> None:
    settings = make_settings()
    token = create_internal_token(
        Settings(internal_jwt_secret="unit-secret-0123456789abcdef0123456789", internal_jwt_issuer="someone-else")
    )
    with pytest.raises(Unauthorized):
        decode_internal_token(token, settings)
