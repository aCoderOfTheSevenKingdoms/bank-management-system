import json
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from app.enums import TransactionType
from app.schemas.transaction import MoneyIn, TransactionFilter, TransactionRead

# Pins the per-transaction cap configured on MoneyIn.amount.
# Update this if the schema limit changes (e.g. to the scope's 10,000).
MAX_AMOUNT = Decimal("50000")


# --- MoneyIn ---------------------------------------------------------------


@pytest.mark.parametrize("amount", ["0.01", "10.00", "9999.99", "50000.00"])
def test_money_in_accepts_valid_amounts(amount):
    result = MoneyIn(amount=amount)
    assert result.amount == Decimal(amount)
    assert isinstance(result.amount, Decimal)


def test_money_in_accepts_decimal_and_float_inputs():
    assert MoneyIn(amount=Decimal("12.34")).amount == Decimal("12.34")
    assert MoneyIn(amount=10.5).amount == Decimal("10.5")


@pytest.mark.parametrize("amount", ["0", "0.00", "-1", "-0.01"])
def test_money_in_rejects_zero_and_negative(amount):
    with pytest.raises(ValidationError) as exc_info:
        MoneyIn(amount=amount)
    assert exc_info.value.errors()[0]["type"] == "greater_than"


@pytest.mark.parametrize("amount", ["0.001", "10.001", "50000.001"])
def test_money_in_rejects_more_than_two_decimal_places(amount):
    with pytest.raises(ValidationError) as exc_info:
        MoneyIn(amount=amount)
    assert exc_info.value.errors()[0]["type"] == "decimal_max_places"


@pytest.mark.parametrize("amount", ["50000.01", "9999999999.99"])
def test_money_in_rejects_amount_over_cap(amount):
    with pytest.raises(ValidationError) as exc_info:
        MoneyIn(amount=amount)
    assert exc_info.value.errors()[0]["type"] == "less_than_equal"


def test_money_in_rejects_more_than_12_digits():
    with pytest.raises(ValidationError) as exc_info:
        MoneyIn(amount="1000000000000")
    assert exc_info.value.errors()[0]["type"] == "decimal_max_digits"


@pytest.mark.parametrize("amount", ["abc", "10,00", "NaN", "Infinity"])
def test_money_in_rejects_non_numeric_or_non_finite(amount):
    with pytest.raises(ValidationError):
        MoneyIn(amount=amount)


def test_money_in_rejects_bool():
    with pytest.raises(ValidationError):
        MoneyIn(amount=True)


def test_money_in_rejects_unknown_field():
    with pytest.raises(ValidationError) as exc_info:
        MoneyIn(amount="10.00", currency="USD")
    assert exc_info.value.errors()[0]["type"] == "extra_forbidden"


def test_money_in_requires_amount():
    with pytest.raises(ValidationError) as exc_info:
        MoneyIn()
    assert exc_info.value.errors()[0]["type"] == "missing"


# --- TransactionRead -------------------------------------------------------


def _transaction_row(**overrides):
    """Attribute-style stand-in for a Transaction ORM row."""
    defaults = dict(
        id=uuid4(),
        type="deposit",
        amount=Decimal("100.00"),
        balance_after=Decimal("250.00"),
        related_account_id=None,
        created_at=datetime(2026, 1, 15, 10, 30, tzinfo=UTC),
    )
    return SimpleNamespace(**{**defaults, **overrides})


def test_transaction_read_from_orm_like_object():
    row = _transaction_row()
    result = TransactionRead.model_validate(row)
    assert result.id == row.id
    assert result.type is TransactionType.DEPOSIT
    assert result.amount == Decimal("100.00")
    assert result.balance_after == Decimal("250.00")
    assert result.related_account_id is None
    assert result.created_at == row.created_at


def test_transaction_read_defaults_missing_related_account_id_to_none():
    row = _transaction_row()
    del row.related_account_id
    assert TransactionRead.model_validate(row).related_account_id is None


def test_transaction_read_coerces_uuid_strings():
    related_id = uuid4()
    row = _transaction_row(
        id=str(uuid4()),
        type="transfer_out",
        related_account_id=str(related_id),
    )
    result = TransactionRead.model_validate(row)
    assert isinstance(result.id, UUID)
    assert result.related_account_id == related_id
    assert result.type is TransactionType.TRANSFER_OUT


@pytest.mark.parametrize("tx_type", [t.value for t in TransactionType])
def test_transaction_read_accepts_all_transaction_types(tx_type):
    result = TransactionRead.model_validate(_transaction_row(type=tx_type))
    assert result.type == tx_type


def test_transaction_read_rejects_invalid_type():
    with pytest.raises(ValidationError):
        TransactionRead.model_validate(_transaction_row(type="transfer"))


def test_transaction_read_requires_core_fields():
    with pytest.raises(ValidationError) as exc_info:
        TransactionRead.model_validate(SimpleNamespace(id=uuid4()))
    missing = {
        err["loc"][0] for err in exc_info.value.errors() if err["type"] == "missing"
    }
    assert missing == {"type", "amount", "balance_after", "created_at"}


def test_transaction_read_serializes_money_as_strings_in_json():
    result = TransactionRead.model_validate(_transaction_row())
    data = json.loads(result.model_dump_json())
    assert data["amount"] == "100.00"
    assert data["balance_after"] == "250.00"
    assert data["type"] == "deposit"


# --- TransactionFilter -----------------------------------------------------


def test_transaction_filter_defaults():
    filt = TransactionFilter()
    assert filt.type is None
    assert filt.limit == 20
    assert filt.offset == 0


@pytest.mark.parametrize("tx_type", [t.value for t in TransactionType])
def test_transaction_filter_accepts_valid_type(tx_type):
    assert TransactionFilter(type=tx_type).type == TransactionType(tx_type)


def test_transaction_filter_rejects_invalid_type():
    with pytest.raises(ValidationError):
        TransactionFilter(type="transfer")


@pytest.mark.parametrize("limit", [1, 100])
def test_transaction_filter_accepts_limit_bounds(limit):
    assert TransactionFilter(limit=limit).limit == limit


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_transaction_filter_rejects_bad_limit(limit):
    with pytest.raises(ValidationError):
        TransactionFilter(limit=limit)


def test_transaction_filter_rejects_negative_offset():
    with pytest.raises(ValidationError):
        TransactionFilter(offset=-1)
