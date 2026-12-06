from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.db.enums import DeviceType, OrderStatus
from app.modules.clients.phones import normalize_phone
from app.modules.clients.schemas import Email, FullName, Phone

Problem = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
ReopenReason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)
]


class NewClient(BaseModel):
    full_name: FullName
    phone: Phone
    email: Email | None = None

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value: str) -> str:
        return normalize_phone(value)

    @field_validator("email")
    @classmethod
    def _blank_email(cls, value: str | None) -> str | None:
        return value or None


class NewDevice(BaseModel):
    type: DeviceType
    brand: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    model: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    serial_number: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=100)
    ] | None = None


class OrderCreate(BaseModel):
    client_id: int | None = None
    device_id: int | None = None
    new_client: NewClient | None = None
    new_device: NewDevice | None = None
    reported_problem: Problem
    intake_condition: OptionalText | None = None
    accessories: OptionalText | None = None
    master_ids: list[int] = Field(default_factory=list)


class OrderUpdate(BaseModel):
    reported_problem: Problem | None = None
    intake_condition: OptionalText | None = None
    accessories: OptionalText | None = None


class StatusChange(BaseModel):
    status: OrderStatus
    comment: Comment | None = None


class AssignmentsRequest(BaseModel):
    master_ids: list[int] = Field(min_length=1)


class ReopenRequest(BaseModel):
    reason: ReopenReason


class OrderClientRef(BaseModel):
    id: int
    full_name: str


class OrderDeviceRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: DeviceType
    brand: str
    model: str


class OrderMasterRef(BaseModel):
    id: int
    full_name: str
    is_primary: bool
    assignment_id: int


class OrderListItem(BaseModel):
    id: int
    number: str
    created_at: datetime
    client: OrderClientRef
    device: OrderDeviceRef
    reported_problem: str
    status: OrderStatus
    masters: list[OrderMasterRef]
    approved_total: Decimal | None = None
    paid_total: Decimal | None = None


class OrderListResponse(BaseModel):
    items: list[OrderListItem]
    total: int
    page: int
    page_size: int


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: OrderStatus | None
    to_status: OrderStatus
    comment: str | None
    created_at: datetime
    changed_by: dict


class HistoryResponse(BaseModel):
    items: list[HistoryItem]


class OrderDates(BaseModel):
    date_from: date | None = None
    date_to: date | None = None
