from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.db.enums import PaymentMethod
from app.modules.inventory.schemas import UserRef

Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Reason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)
]


class FinanceOut(BaseModel):
    works_total: Decimal
    parts_total: Decimal
    current_total: Decimal
    approved_total: Decimal | None = None
    payments_total: Decimal
    refunds_total: Decimal
    paid_total: Decimal
    purchase_cost: Decimal | None = None
    balance: Decimal | None = None
    margin: Decimal | None = None
    payment_state: Literal["unpaid", "partial", "paid"]


class PaymentCreate(BaseModel):
    amount: Amount
    method: PaymentMethod
    paid_at: datetime | None = None
    comment: Comment | None = None


class RefundOut(BaseModel):
    id: int
    payment_id: int
    amount: Decimal
    reason: str
    created_by: UserRef
    created_at: datetime


class PaymentOut(BaseModel):
    id: int
    amount: Decimal
    method: PaymentMethod
    paid_at: datetime
    created_by: UserRef
    comment: str | None = None
    created_at: datetime
    refunds: list[RefundOut] = []


class PaymentListResponse(BaseModel):
    items: list[PaymentOut]
    total: int


class RefundCreate(BaseModel):
    amount: Amount
    reason: Reason


class RefundListResponse(BaseModel):
    items: list[RefundOut]
    total: int
