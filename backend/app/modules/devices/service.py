from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.db.enums import Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.devices.schemas import DeviceCreate, DeviceUpdate


def _master_has_device(db: Session, device_id: int, master_id: int) -> bool:
    stmt = (
        select(RepairOrder.id)
        .join(OrderAssignment, OrderAssignment.order_id == RepairOrder.id)
        .where(
            RepairOrder.device_id == device_id,
            OrderAssignment.master_id == master_id,
            OrderAssignment.unassigned_at.is_(None),
        )
        .limit(1)
    )
    return db.scalar(stmt) is not None


def list_client_devices(db: Session, client_id: int) -> list[Device]:
    if db.get(Client, client_id) is None:
        raise NotFound("client_not_found", "Клиент не найден")
    return list(
        db.scalars(
            select(Device)
            .where(Device.client_id == client_id)
            .order_by(Device.created_at.desc())
        ).all()
    )


def list_devices(
    db: Session,
    client_id: int | None,
    device_type: str | None,
    search: str | None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Device, str]], int]:
    stmt = select(Device, Client.full_name).join(
        Client, Client.id == Device.client_id
    )
    if client_id is not None:
        stmt = stmt.where(Device.client_id == client_id)
    if device_type is not None:
        stmt = stmt.where(Device.type == device_type)
    term = (search or "").strip()
    if term:
        stmt = stmt.where(
            or_(
                Device.serial_number.ilike(f"%{term}%"),
                Device.brand.ilike(f"%{term}%"),
                Device.model.ilike(f"%{term}%"),
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = list(
        db.execute(
            stmt.order_by(Device.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return items, total


def create_device(db: Session, payload: DeviceCreate, actor: User) -> Device:
    if db.get(Client, payload.client_id) is None:
        raise NotFound("client_not_found", "Клиент не найден")

    device = Device(
        client_id=payload.client_id,
        type=payload.type,
        brand=payload.brand,
        model=payload.model,
        serial_number=payload.serial_number,
        notes=payload.notes,
    )
    db.add(device)
    db.flush()
    audit.log(
        db,
        actor,
        "device.created",
        "device",
        device.id,
        f"Создано устройство {device.brand} {device.model}",
    )
    db.commit()
    db.refresh(device)
    return device


def update_device(db: Session, device_id: int, payload: DeviceUpdate, actor: User) -> Device:
    device = db.get(Device, device_id)
    if device is None:
        raise NotFound("device_not_found", "Устройство не найдено")
    if payload.client_id is not None and payload.client_id != device.client_id:
        raise Conflict(
            "device_owner_immutable", "Устройство нельзя перенести к другому клиенту"
        )

    for field in ("type", "brand", "model", "serial_number", "notes"):
        value = getattr(payload, field)
        if value is not None:
            setattr(device, field, value)

    audit.log(
        db,
        actor,
        "device.updated",
        "device",
        device.id,
        f"Изменено устройство {device.brand} {device.model}",
    )
    db.commit()
    db.refresh(device)
    return device


def get_device(db: Session, device_id: int, user: User) -> dict:
    device = db.get(Device, device_id)
    if device is None or (
        user.role == Role.master and not _master_has_device(db, device_id, user.id)
    ):
        raise NotFound("not_found", "Устройство не найдено")

    client = db.get(Client, device.client_id)
    order_stmt = select(RepairOrder).where(RepairOrder.device_id == device_id)
    if user.role == Role.master:
        order_stmt = order_stmt.join(
            OrderAssignment, OrderAssignment.order_id == RepairOrder.id
        ).where(
            OrderAssignment.master_id == user.id,
            OrderAssignment.unassigned_at.is_(None),
        )
    orders = list(
        db.scalars(order_stmt.order_by(RepairOrder.created_at.desc())).all()
    )
    return {
        "id": device.id,
        "client_id": device.client_id,
        "type": device.type,
        "brand": device.brand,
        "model": device.model,
        "serial_number": device.serial_number,
        "notes": device.notes,
        "created_at": device.created_at,
        "updated_at": device.updated_at,
        "client": {"id": client.id, "full_name": client.full_name, "phone": client.phone},
        "orders": orders,
    }
