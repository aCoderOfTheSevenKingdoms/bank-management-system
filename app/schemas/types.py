import re
from typing import Annotated

from pydantic import AfterValidator, SecretStr, StringConstraints, Field
from decimal import Decimal

AccountNumber = Annotated[str, StringConstraints(pattern=r"^\d{10}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

_PIN_RE = re.compile(r"[0-9]{4}")


def _validate_pin(value: SecretStr) -> SecretStr:
    if not _PIN_RE.fullmatch(value.get_secret_value()):
        raise ValueError("pin must be exactly 4 digits")
    return value


Pin = Annotated[SecretStr, AfterValidator(_validate_pin)]

Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
