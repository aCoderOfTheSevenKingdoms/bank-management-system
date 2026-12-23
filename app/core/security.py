from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from pydantic import SecretStr

from app.core.config import settings
from app.core.errors import AuthenticationError

_ph = PasswordHasher()

def hash_pin(pin: str | SecretStr) -> str:
    raw_pin = pin.get_secret_value() if isinstance(pin, SecretStr) else pin
    return _ph.hash(raw_pin)

def verify_pin(pin: str | SecretStr, pin_hash: str) -> bool:
    raw_pin = pin.get_secret_value() if isinstance(pin, SecretStr) else pin
    try:
        return _ph.verify(pin_hash, raw_pin)
    except (InvalidHashError, VerificationError):
        return False

def create_access_token(account_number: str, expires_delta: timedelta | None = None) -> str:
    ist = ZoneInfo("Asia/Kolkata")
    now = datetime.now(ist)
    payload = {
        "sub": account_number,
        "iat": now,
        "exp": now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm)
    return token

def decode_access_token(token: str) -> str:
    try:
        payload = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm])
        data = payload.get("sub")
        if type(data) != str or len(data) == 0:
            raise AuthenticationError("Invalid user")
        return data
    except jwt.InvalidTokenError:
        raise AuthenticationError("Invalid or expired token")     