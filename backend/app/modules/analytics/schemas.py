from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class OrderRow(BaseModel):
    id: int
    number: str
    status: str
    created_at: datetime
    client_name: str
    device_name: str


class SummaryOut(BaseModel):
    date_from: date
    date_to: date
    orders_by_status: dict[str, int]
    created_count: int
    completed_count: int
    revenue: Decimal | None = None
    recent_orders: list[OrderRow]
    attention_orders: list[OrderRow]


class StatusListOut(BaseModel):
    items: dict[str, int]


class MasterLoadRow(BaseModel):
    master_id: int
    name: str
    active_orders: int
    works_count: int
    share: Decimal


class MasterLoadOut(BaseModel):
    items: list[MasterLoadRow]


class RevenueOut(BaseModel):
    date_from: date
    date_to: date
    payments_total: Decimal
    refunds_total: Decimal
    revenue: Decimal
