from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.db.enums import DeviceType, OrderStatus
from app.modules.clients.phones import normalize_phone

FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ClientBase(BaseModel):
    full_name: FullName
    phone: Phone
    email: Email | None = None
    note: Note | None = None

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value: str) -> str:
        return normalize_phone(value)

    @field_validator("email")
    @classmethod
    def _blank_email(cls, value: str | None) -> str | None:
        return value or None


class ClientCreate(ClientBase):
    pass


class ClientUpdate(BaseModel):
    full_name: FullName | None = None
    phone: Phone | None = None
    email: Email | None = None
    note: Note | None = None

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value: str | None) -> str | None:
        return normalize_phone(value) if value is not None else None

    @field_validator("email")
    @classmethod
    def _blank_email(cls, value: str | None) -> str | None:
        return value or None


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    email: str | None
    note: str | None
    created_at: datetime


class ClientListItem(ClientOut):
    orders_count: int


class ClientDeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: DeviceType
    brand: str
    model: str
    serial_number: str | None


class ClientOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    status: OrderStatus
    created_at: datetime


class ClientCardOut(ClientOut):
    orders_count: int
    devices: list[ClientDeviceOut]
    orders: list[ClientOrderOut]


class ClientDuplicateMatch(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str


class ClientDuplicateResponse(BaseModel):
    duplicate: bool
    clients: list[ClientDuplicateMatch]


class ClientListResponse(BaseModel):
    items: list[ClientListItem]
    total: int
    page: int
    page_size: int


class ClientDeviceListResponse(BaseModel):
    items: list[ClientDeviceOut]
