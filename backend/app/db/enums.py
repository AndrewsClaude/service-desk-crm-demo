import enum

from sqlalchemy import Enum


class Role(str, enum.Enum):
    director = "director"
    manager = "manager"
    master = "master"


class OrderStatus(str, enum.Enum):
    new = "new"
    accepted = "accepted"
    diagnostics = "diagnostics"
    estimate_pending = "estimate_pending"
    waiting_parts = "waiting_parts"
    in_repair = "in_repair"
    ready = "ready"
    issued = "issued"
    cancelled = "cancelled"


class DeviceType(str, enum.Enum):
    smartphone = "smartphone"
    laptop = "laptop"
    tablet = "tablet"
    desktop = "desktop"


class EstimateStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    superseded = "superseded"


class OrderPartStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class StockMovementType(str, enum.Enum):
    receipt = "receipt"
    write_off = "write_off"
    adjustment = "adjustment"


class PaymentMethod(str, enum.Enum):
    cash = "cash"
    card = "card"
    transfer = "transfer"


def pg_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    return Enum(enum_cls, name=name, values_callable=lambda cls: [member.value for member in cls])
