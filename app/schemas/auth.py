from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.types import AccountNumber, Pin


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_number: AccountNumber
    pin: Pin


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(gt=0)


class PinReset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    old_pin: Pin
    new_pin: Pin

    @model_validator(mode="after")
    def new_pin_must_differ(self) -> "PinReset":
        if self.new_pin.get_secret_value() == self.old_pin.get_secret_value():
            raise ValueError("new pin must differ from old pin")
        return self
