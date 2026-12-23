from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.core.errors import AuthenticationError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_pin,
    verify_pin,
)

ACCOUNT_NUMBER = "0123456789"


def _decode_unverified(token: str) -> dict:
    return jwt.decode(token, options={"verify_signature": False})


def test_hash_pin_differs_from_pin_and_verifies():
    hashed = hash_pin("1234")
    assert hashed != "1234"
    assert hashed.startswith("$argon2")
    assert verify_pin("1234", hashed) is True
    assert verify_pin("9999", hashed) is False


def test_hash_pin_accepts_secret_str():
    pin = SecretStr("1234")
    hashed = hash_pin(pin)
    assert verify_pin(pin, hashed) is True
    assert verify_pin("1234", hashed) is True


def test_round_trip():
    token = create_access_token(ACCOUNT_NUMBER)
    assert isinstance(token, str)
    assert len(token.split(".")) == 3
    assert decode_access_token(token) == ACCOUNT_NUMBER


def test_default_expiry():
    token = create_access_token(ACCOUNT_NUMBER)
    payload = _decode_unverified(token)
    assert payload["exp"] - payload["iat"] == settings.access_token_expire_minutes * 60


def test_custom_expiry():
    token = create_access_token(ACCOUNT_NUMBER, expires_delta=timedelta(minutes=5))
    payload = _decode_unverified(token)
    assert payload["exp"] - payload["iat"] == 300


def test_expired_token_rejected():
    token = create_access_token(ACCOUNT_NUMBER, expires_delta=timedelta(seconds=-1))
    with pytest.raises(AuthenticationError):
        decode_access_token(token)


def test_tampered_token_rejected():
    header, payload, signature = create_access_token(ACCOUNT_NUMBER).split(".")
    first = "A" if signature[0] != "A" else "B"
    tampered = ".".join([header, payload, first + signature[1:]])
    with pytest.raises(AuthenticationError):
        decode_access_token(tampered)


def test_token_signed_with_other_secret_rejected():
    now = datetime.now(UTC)
    token = jwt.encode(
        {"sub": ACCOUNT_NUMBER, "iat": now, "exp": now + timedelta(minutes=5)},
        "other-secret",
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AuthenticationError):
        decode_access_token(token)


@pytest.mark.parametrize("token", ["", "abc", "a.b.c"])
def test_malformed_token_rejected(token):
    with pytest.raises(AuthenticationError):
        decode_access_token(token)


@pytest.mark.parametrize("sub", [None, 123, ""])
def test_invalid_subject_rejected(sub):
    now = datetime.now(UTC)
    payload = {"exp": now + timedelta(minutes=5)}
    if sub is not None:
        payload["sub"] = sub
    token = jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AuthenticationError):
        decode_access_token(token)


def test_token_with_disallowed_algorithm_rejected():
    now = datetime.now(UTC)
    other_algorithm = "HS512" if settings.jwt_algorithm != "HS512" else "HS384"
    token = jwt.encode(
        {"sub": ACCOUNT_NUMBER, "iat": now, "exp": now + timedelta(minutes=5)},
        settings.jwt_secret.get_secret_value(),
        algorithm=other_algorithm,
    )
    with pytest.raises(AuthenticationError):
        decode_access_token(token)
