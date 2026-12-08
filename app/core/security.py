from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_ph = PasswordHasher()

def hash_pin(pin: str) -> str:
    return _ph.hash(pin)

def verify_pin(pin: str, pin_hash: str) -> bool:
    try:
        return _ph.verify(pin_hash, pin)
    except VerifyMismatchError:
        return False