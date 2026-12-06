from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, NotFound
from app.db.enums import Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.clients.phones import normalize_phone, phone_digits
from app.modules.clients.schemas import ClientCreate, ClientUpdate


def _orders_count_column():
    return (
        select(func.count(RepairOrder.id))
        .where(RepairOrder.client_id == Client.id)
        .correlate(Client)
        .scalar_subquery()
    )


def _apply_search(stmt: Select, search: str | None) -> Select:
    term = (search or "").strip()
    if not term:
        return stmt
    digits = phone_digits(term)
    patterns = [
        Client.full_name.ilike(f"%{term}%"),
        Client.email.ilike(f"%{term}%"),
    ]
    if digits:
        patterns.append(
            func.regexp_replace(Client.phone, r"\D", "", "g").like(f"%{digits}%")
        )
    return stmt.where(or_(*patterns))


def list_clients(
    db: Session, search: str | None, page: int, page_size: int
) -> tuple[list[tuple[Client, int]], int]:
    stmt = _apply_search(
        select(Client, _orders_count_column().label("orders_count")), search
    )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(Client.full_name).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return [(client, int(count or 0)) for client, count in rows], total


def check_duplicate(db: Session, phone: str) -> tuple[bool, list[Client]]:
    try:
        normalized = normalize_phone(phone)
    except ValueError as error:
        raise BadRequest("validation_failed", "Введите телефон") from error
    matches = list(db.scalars(select(Client).where(Client.phone == normalized)).all())
    return bool(matches), matches


def create_client(db: Session, payload: ClientCreate, actor: User) -> Client:
    client = Client(
        full_name=payload.full_name,
        phone=normalize_phone(payload.phone),
        email=payload.email,
        note=payload.note,
    )
    db.add(client)
    db.flush()
    audit.log(
        db,
        actor,
        "client.created",
        "client",
        client.id,
        f"Создан клиент {client.full_name}",
    )
    db.commit()
    db.refresh(client)
    return client


def orders_count(db: Session, client_id: int) -> int:
    return (
        db.scalar(
            select(func.count(RepairOrder.id)).where(RepairOrder.client_id == client_id)
        )
        or 0
    )


def update_client(
    db: Session, client_id: int, payload: ClientUpdate, actor: User
) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise NotFound("client_not_found", "Клиент не найден")

    if payload.full_name is not None:
        client.full_name = payload.full_name
    if payload.phone is not None:
        client.phone = normalize_phone(payload.phone)
    if payload.email is not None:
        client.email = payload.email
    if payload.note is not None:
        client.note = payload.note

    audit.log(
        db,
        actor,
        "client.updated",
        "client",
        client.id,
        f"Изменён клиент {client.full_name}",
    )
    db.commit()
    db.refresh(client)
    return client


def _master_has_client(db: Session, client_id: int, master_id: int) -> bool:
    stmt = (
        select(RepairOrder.id)
        .join(OrderAssignment, OrderAssignment.order_id == RepairOrder.id)
        .where(
            RepairOrder.client_id == client_id,
            OrderAssignment.master_id == master_id,
            OrderAssignment.unassigned_at.is_(None),
        )
        .limit(1)
    )
    return db.scalar(stmt) is not None


def _master_order_ids(master_id: int):
    return (
        select(RepairOrder.id)
        .join(OrderAssignment, OrderAssignment.order_id == RepairOrder.id)
        .where(
            OrderAssignment.master_id == master_id,
            OrderAssignment.unassigned_at.is_(None),
        )
    )


def _master_device_ids(master_id: int):
    return (
        select(RepairOrder.device_id)
        .join(OrderAssignment, OrderAssignment.order_id == RepairOrder.id)
        .where(
            OrderAssignment.master_id == master_id,
            OrderAssignment.unassigned_at.is_(None),
        )
    )


def get_client(db: Session, client_id: int, user: User) -> dict:
    client = db.get(Client, client_id)
    if client is None or (
        user.role == Role.master
        and not _master_has_client(db, client_id, user.id)
    ):
        raise NotFound("not_found", "Клиент не найден")

    device_stmt = select(Device).where(Device.client_id == client_id)
    order_stmt = select(RepairOrder).where(RepairOrder.client_id == client_id)
    count_stmt = select(func.count(RepairOrder.id)).where(
        RepairOrder.client_id == client_id
    )
    if user.role == Role.master:
        order_ids = _master_order_ids(user.id)
        device_ids = _master_device_ids(user.id)
        order_stmt = order_stmt.where(RepairOrder.id.in_(order_ids))
        device_stmt = device_stmt.where(Device.id.in_(device_ids))
        count_stmt = count_stmt.where(RepairOrder.id.in_(order_ids))

    devices = list(db.scalars(device_stmt.order_by(Device.created_at.desc())).all())
    orders = list(
        db.scalars(
            order_stmt.order_by(RepairOrder.created_at.desc()).limit(20)
        ).all()
    )
    orders_count = db.scalar(count_stmt) or 0

    return {
        "id": client.id,
        "full_name": client.full_name,
        "phone": client.phone,
        "email": client.email,
        "note": client.note,
        "created_at": client.created_at,
        "orders_count": int(orders_count),
        "devices": devices,
        "orders": orders,
    }
