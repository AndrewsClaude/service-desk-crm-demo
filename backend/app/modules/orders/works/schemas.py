from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]


class WorkCreate(BaseModel):
    title: Title
    description: OptionalText | None = None
    executor_id: int | None = None
    performed_at: datetime | None = None
    cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    comment: OptionalText | None = None


class WorkUpdate(BaseModel):
    title: Title | None = None
    description: OptionalText | None = None
    performed_at: datetime | None = None
    cost: Decimal | None = Field(default=None, ge=0)
    comment: OptionalText | None = None


class ExecutorRef(BaseModel):
    id: int
    full_name: str


class WorkOut(BaseModel):
    id: int
    order_id: int
    title: str
    description: str | None
    executor: ExecutorRef
    performed_at: datetime
    cost: Decimal
    comment: str | None
    created_at: datetime


class WorkListResponse(BaseModel):
    items: list[WorkOut]
