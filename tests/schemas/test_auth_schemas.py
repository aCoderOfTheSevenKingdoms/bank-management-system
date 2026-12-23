import pytest
from pydantic import ValidationError

from app.schemas.auth import LoginRequest, PinReset, TokenResponse


def test_login_request_valid():
    req = LoginRequest(account_number="0123456789", pin="1234")
    assert req.account_number == "0123456789"
    assert req.pin.get_secret_value() == "1234"
    assert "1234" not in repr(req.pin)


@pytest.mark.parametrize("account_number", ["123", "12345678901", "12345abcde"])
def test_login_request_rejects_bad_account_number(account_number):
    with pytest.raises(ValidationError):
        LoginRequest(account_number=account_number, pin="1234")


@pytest.mark.parametrize("pin", ["123", "12345", "12a4", "    "])
def test_login_request_rejects_bad_pin(pin):
    with pytest.raises(ValidationError):
        LoginRequest(account_number="0123456789", pin=pin)


def test_login_request_rejects_unknown_field():
    with pytest.raises(ValidationError):
        LoginRequest(account_number="0123456789", pin="1234", extra="x")


def test_token_response_defaults():
    token = TokenResponse(access_token="abc", expires_in=1800)
    assert token.token_type == "bearer"
    assert token.expires_in == 1800


@pytest.mark.parametrize("expires_in", [0, -1, "abc"])
def test_token_response_rejects_bad_expires_in(expires_in):
    with pytest.raises(ValidationError):
        TokenResponse(access_token="abc", expires_in=expires_in)


def test_pin_reset_valid():
    reset = PinReset(old_pin="1234", new_pin="5678")
    assert reset.old_pin.get_secret_value() == "1234"
    assert reset.new_pin.get_secret_value() == "5678"


def test_pin_reset_rejects_same_pin():
    with pytest.raises(ValidationError):
        PinReset(old_pin="1234", new_pin="1234")


@pytest.mark.parametrize("pin", ["123", "12345", "12a4"])
def test_pin_reset_rejects_bad_pin_format(pin):
    with pytest.raises(ValidationError):
        PinReset(old_pin=pin, new_pin="5678")
    with pytest.raises(ValidationError):
        PinReset(old_pin="1234", new_pin=pin)


def test_pin_reset_rejects_unknown_field():
    with pytest.raises(ValidationError):
        PinReset(old_pin="1234", new_pin="5678", extra="x")
