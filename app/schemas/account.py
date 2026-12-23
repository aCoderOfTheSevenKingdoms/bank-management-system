from datetime import date, datetime
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    field_serializer,
    field_validator,
    model_validator,
)

from app.enums import AccountStatus
from app.schemas.types import Name, Pin

MIN_AGE = 18

def _years_ago(today: date, years: int) -> date:
    """Same calendar day `years` ago; Feb 29 falls back to Feb 28."""
    try:
        return today.replace(year=today.year - years)
    except ValueError: # today is Feb 29 and the target year isn't a leap year
        return today.replace(year=today.year - years, day=28) 

class AccountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    date_of_birth: date
    email: EmailStr
    pin: Pin

    @field_validator('date_of_birth', mode="after")
    @classmethod
    def validate_age(cls, dob: date) -> date:
        today = date.today()
        if dob > today:
            raise ValueError("date_of_birth cannot be in the future")
        if dob > _years_ago(today, MIN_AGE):
            raise ValueError(f"must be at least {MIN_AGE} years old")
        return dob

class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid") # unknown fields -> 422

    name: Name | None = None
    email: EmailStr | None = None

    @model_validator(mode="after")
    def at_least_one_field(self):
        if self.name is None and self.email is None:
            raise ValueError("provide at least one of: name, email")
        return self



class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    date_of_birth: date
    email: str

class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_number: str
    balance: Decimal
    status: AccountStatus
    customer: CustomerRead
    created_at: datetime

    @field_serializer("balance", when_used="json")
    def _serialize_balance(self, value: Decimal) -> float:
        return float(value)
