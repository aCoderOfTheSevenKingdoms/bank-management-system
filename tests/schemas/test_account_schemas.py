from datetime import date, timedelta
from app.schemas.account import AccountCreate, AccountUpdate
import pytest
from pydantic import ValidationError

def valid(**overrides):
    base = {"name": "Omm", "email": "omm@example.com", "date_of_birth": date(2000, 1, 1), "pin": "1234"}
    return {**base, **overrides}

def test_valid_payload_passes():
    assert AccountCreate(**valid()).name == "Omm"   

def test_age_boundary_exactly_18_ok_but_17_rejected():
    today = date.today()
    eighteen = today.replace(year=today.year - 18)
    AccountCreate(**valid(date_of_birth=eighteen)) # no error
    with pytest.raises(ValidationError):
        AccountCreate(**valid(date_of_birth=eighteen + timedelta(days=1)))

@pytest.mark.parametrize("pin", ["123", "12345", "12a4", "    "])
def test_bad_pins(pin):
    with pytest.raises(ValidationError):
        AccountCreate(**valid(pin=pin))

def test_whitespace_name_rejected():
    with pytest.raises(ValidationError):
        AccountCreate(**valid(name="   "))

def test_update_rejects_empty_and_unknown_fields():
    with pytest.raises(ValidationError):
        AccountUpdate()
    with pytest.raises(ValidationError):
        AccountUpdate(name="X", balance=100)        