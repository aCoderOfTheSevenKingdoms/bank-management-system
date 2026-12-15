from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from pydantic import SecretStr

_ph = PasswordHasher()

def hash_pin(pin: str | SecretStr) -> str:
    raw_pin = pin.get_secret_value() if isinstance(pin, SecretStr) else pin
    return _ph.hash(raw_pin)

def verify_pin(pin: str | SecretStr, pin_hash: str) -> bool:
    raw_pin = pin.get_secret_value() if isinstance(pin, SecretStr) else pin
    try:
        return _ph.verify(pin_hash, raw_pin)
    except VerifyMismatchError:
        return False