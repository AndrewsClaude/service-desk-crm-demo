from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.db.enums import DeviceType, OrderStatus

Brand = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ModelName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Serial = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class DeviceCreate(BaseModel):
    client_id: int
    type: DeviceType
    brand: Brand
    model: ModelName
    serial_number: Serial | None = None
    notes: Notes | None = None


class DeviceUpdate(BaseModel):
    client_id: int | None = None
    type: DeviceType | None = None
    brand: Brand | None = None
    model: ModelName | None = None
    serial_number: Serial | None = None
    notes: Notes | None = None


class ClientSummary(BaseModel):
    id: int
    full_name: str
    phone: str


class DeviceOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    status: OrderStatus
    created_at: datetime


class DeviceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    client_name: str | None = None
    type: DeviceType
    brand: str
    model: str
    serial_number: str | None


class DeviceOut(DeviceSummary):
    notes: str | None
    created_at: datetime
    updated_at: datetime | None


class DeviceCardOut(DeviceOut):
    client: ClientSummary
    orders: list[DeviceOrderOut]


class DeviceListResponse(BaseModel):
    items: list[DeviceSummary]
    total: int
    page: int
    page_size: int
