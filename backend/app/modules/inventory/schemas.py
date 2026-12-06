from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Unit = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Quantity = Annotated[int, Field(ge=0)]


class PartCreate(BaseModel):
    name: Name
    sku: Sku
    category: Category
    unit: Unit = "шт"
    purchase_price: Money
    sale_price: Money
    min_quantity: Quantity = 0
    notes: Note | None = None


class PartUpdate(BaseModel):
    name: Name | None = None
    category: Category | None = None
    unit: Unit | None = None
    purchase_price: Money | None = None
    sale_price: Money | None = None
    min_quantity: Quantity | None = None
    notes: Note | None = None


class PartOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str
    category: str
    unit: str
    quantity_on_hand: int
    min_quantity: int | None = None
    purchase_price: Decimal | None = None
    sale_price: Decimal
    is_active: bool
    notes: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class PartListResponse(BaseModel):
    items: list[PartOut]
    total: int
    page: int
    page_size: int


class UserRef(BaseModel):
    id: int
    full_name: str


class ReceiptCreate(BaseModel):
    part_id: int
    quantity: Annotated[int, Field(gt=0)]
    unit_purchase_price: Money
    unit_sale_price: Money | None = None
    comment: Note | None = None


class MovementOut(BaseModel):
    id: int
    part_id: int
    type: str
    quantity_delta: int
    unit_purchase_price: Decimal | None = None
    unit_sale_price: Decimal | None = None
    order_id: int | None = None
    order_part_id: int | None = None
    user: UserRef
    comment: str | None = None
    created_at: datetime


class ReceiptOut(BaseModel):
    movement: MovementOut
    part: PartOut


class MovementListResponse(BaseModel):
    items: list[MovementOut]
    total: int
    page: int
    page_size: int
