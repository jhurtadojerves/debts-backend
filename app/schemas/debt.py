import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, field_validator

from app.schemas.user import UserPublic

DebtDirection = Literal["i_owe", "they_owe_me"]
DebtStatus = Literal["pending", "confirmed", "settled"]


class CreateDebtInput(BaseModel):
    counterparty_email: EmailStr
    direction: DebtDirection
    amount: Decimal
    currency: str = "MXN"
    description: str

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be greater than 0")
        return v

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: str) -> str:
        return v.upper()


class DebtSchema(BaseModel):
    id: uuid.UUID
    created_by: UserPublic
    counterparty_email: str
    counterparty: UserPublic | None
    direction: DebtDirection
    amount: Decimal
    currency: str
    description: str
    status: DebtStatus
    confirmed_at: datetime | None
    can_confirm: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaginatedDebts(BaseModel):
    items: list[DebtSchema]
    total: int
    page: int
    page_size: int
