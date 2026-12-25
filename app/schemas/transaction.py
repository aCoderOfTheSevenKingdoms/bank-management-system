from pydantic import BaseModel, ConfigDict, Field
from app.schemas.types import Money
from decimal import Decimal
from uuid import UUID
from app.enums import TransactionType
from datetime import datetime
from app.schemas.common import PaginationParams

class MoneyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Money = Field(le=Decimal("50000"))


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: TransactionType
    amount: Decimal
    balance_after: Decimal
    related_account_id: UUID | None = None
    created_at: datetime

class TransactionFilter(PaginationParams):
    type: TransactionType | None = None