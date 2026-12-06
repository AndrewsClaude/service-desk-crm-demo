from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import assert_order_access, ensure_master_role
from app.core.errors import BadRequest, Conflict, NotFound
from app.db.enums import OrderStatus, Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.diagnostic import Diagnostic
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.order_part import OrderPart
from app.db.models.order_status_history import OrderStatusHistory
from app.db.models.part import Part
from app.db.models.payment import Payment
from app.db.models.refund import Refund
from app.db.models.repair_work import RepairWork
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.orders import numbering, schemas, status_machine
from app.modules.orders.history import add_history
from app.modules.orders.totals import compute_totals

SORT_FIELDS = {"created_at", "number", "status"}


def get_order(db: Session, order_id: int) -> RepairOrder:
    order = db.get(RepairOrder, order_id)
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    return order


def get_order_for(db: Session, order_id: int, user: User) -> RepairOrder:
    order = get_order(db, order_id)
    assert_order_access(order, user)
    return order


def _assignment_ids(master_id: int):
    return select(OrderAssignment.order_id).where(
        OrderAssignment.master_id == master_id,
        OrderAssignment.unassigned_at.is_(None),
    )


def _masters_payload(db: Session, order: RepairOrder) -> list[dict]:
    active = sorted(
        (item for item in order.assignments if item.unassigned_at is None),
        key=lambda item: item.created_at,
    )
    ids = [item.master_id for item in active]
    users = (
        {user.id: user for user in db.scalars(select(User).where(User.id.in_(ids))).all()}
        if ids
        else {}
    )
    return [
        {
            "id": assignment.master_id,
            "full_name": users[assignment.master_id].full_name,
            "is_primary": index == 0,
            "assignment_id": assignment.id,
        }
        for index, assignment in enumerate(active)
        if assignment.master_id in users
    ]


def _resolve_subject(
    db: Session, payload: schemas.OrderCreate
) -> tuple[Client, Device]:
    if payload.new_client is not None:
        if payload.new_device is None:
            raise BadRequest(
                "validation_failed", "Для нового клиента укажите новое устройство"
            )
        client = Client(
            full_name=payload.new_client.full_name,
            phone=payload.new_client.phone,
            email=payload.new_client.email,
        )
        db.add(client)
        db.flush()
        device = Device(
            client_id=client.id,
            type=payload.new_device.type,
            brand=payload.new_device.brand,
            model=payload.new_device.model,
            serial_number=payload.new_device.serial_number,
        )
        db.add(device)
        db.flush()
        return client, device

    if payload.client_id is None:
        raise BadRequest("validation_failed", "Укажите клиента и устройство")

    client = db.get(Client, payload.client_id)
    if client is None:
        raise NotFound("client_not_found", "Клиент не найден")

    if payload.device_id is None:
        if payload.new_device is None:
            raise BadRequest("validation_failed", "Укажите устройство")
        device = Device(
            client_id=client.id,
            type=payload.new_device.type,
            brand=payload.new_device.brand,
            model=payload.new_device.model,
            serial_number=payload.new_device.serial_number,
        )
        db.add(device)
        db.flush()
        return client, device

    device = db.get(Device, payload.device_id)
    if device is None:
        raise NotFound("device_not_found", "Устройство не найдено")
    if device.client_id != client.id:
        raise BadRequest(
            "device_foreign_client", "Устройство принадлежит другому клиенту"
        )
    return client, device


def create_order(db: Session, payload: schemas.OrderCreate, actor: User) -> RepairOrder:
    master_ids = list(dict.fromkeys(payload.master_ids))
    masters = [ensure_master_role(db, master_id) for master_id in master_ids]
    client, device = _resolve_subject(db, payload)

    order = RepairOrder(
        number=numbering.generate_order_number(db),
        client_id=client.id,
        device_id=device.id,
        reported_problem=payload.reported_problem,
        intake_condition=payload.intake_condition,
        accessories=payload.accessories,
        created_by=actor.id,
        status=OrderStatus.new,
    )
    db.add(order)
    db.flush()

    add_history(db, order, None, order.status, actor)
    for master in masters:
        db.add(
            OrderAssignment(
                order_id=order.id, master_id=master.id, assigned_by=actor.id
            )
        )

    audit.log(
        db,
        actor,
        "order.created",
        "order",
        order.id,
        f"Создана заявка {order.number}",
        {"number": order.number, "client_id": client.id},
    )
    db.commit()
    db.refresh(order)
    return order


def update_order(
    db: Session, order: RepairOrder, payload: schemas.OrderUpdate, actor: User
) -> RepairOrder:
    for field in ("reported_problem", "intake_condition", "accessories"):
        value = getattr(payload, field)
        if value is not None:
            setattr(order, field, value)

    audit.log(
        db,
        actor,
        "order.updated",
        "order",
        order.id,
        f"Изменены данные заявки {order.number}",
    )
    db.commit()
    db.refresh(order)
    return order


def _sum_by_order(db: Session, model, ids: list[int]) -> dict[int, Decimal]:
    if not ids:
        return {}
    rows = db.execute(
        select(model.order_id, func.coalesce(func.sum(model.amount), 0))
        .where(model.order_id.in_(ids))
        .group_by(model.order_id)
    ).all()
    return {order_id: Decimal(str(amount)) for order_id, amount in rows}


def _sort_columns(sort: str | None):
    value = (sort or "-created_at").strip()
    descending = value.startswith("-")
    field = value.lstrip("-")
    if field not in SORT_FIELDS:
        field = "created_at"
        descending = True
    column = getattr(RepairOrder, field)
    return [column.desc() if descending else column.asc(), RepairOrder.id.desc()]


def list_orders(
    db: Session,
    user: User,
    q: str | None,
    status: OrderStatus | None,
    master_id: int | None,
    date_from: date | None,
    date_to: date | None,
    sort: str | None,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    stmt = (
        select(RepairOrder, Client, Device)
        .join(Client, Client.id == RepairOrder.client_id)
        .join(Device, Device.id == RepairOrder.device_id)
        .options(selectinload(RepairOrder.assignments))
    )
    if user.role == Role.master:
        stmt = stmt.where(RepairOrder.id.in_(_assignment_ids(user.id)))
    if master_id is not None:
        stmt = stmt.where(RepairOrder.id.in_(_assignment_ids(master_id)))
    if status is not None:
        stmt = stmt.where(RepairOrder.status == status)
    term = (q or "").strip()
    if term:
        stmt = stmt.where(
            or_(
                RepairOrder.number.ilike(f"%{term}%"),
                Client.full_name.ilike(f"%{term}%"),
                Device.brand.ilike(f"%{term}%"),
                Device.model.ilike(f"%{term}%"),
            )
        )
    if date_from is not None:
        stmt = stmt.where(
            RepairOrder.created_at >= datetime.combine(date_from, time.min, tzinfo=UTC)
        )
    if date_to is not None:
        stmt = stmt.where(
            RepairOrder.created_at
            < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC)
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(*_sort_columns(sort))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    ids = [order.id for order, _, _ in rows]
    payments = _sum_by_order(db, Payment, ids)
    refunds = _sum_by_order(db, Refund, ids)

    items = []
    for order, client, device in rows:
        item = {
            "id": order.id,
            "number": order.number,
            "created_at": order.created_at,
            "client": {"id": client.id, "full_name": client.full_name},
            "device": {
                "id": device.id,
                "type": device.type,
                "brand": device.brand,
                "model": device.model,
            },
            "reported_problem": order.reported_problem,
            "status": order.status,
            "masters": _masters_payload(db, order),
            "approved_total": None,
            "paid_total": None,
        }
        if user.role != Role.master:
            item["approved_total"] = order.approved_total
            item["paid_total"] = payments.get(order.id, Decimal(0)) - refunds.get(
                order.id, Decimal(0)
            )
        items.append(item)
    return items, int(total)


def _part_payload(part: Part, order_part: OrderPart, user: User) -> dict:
    payload = {
        "id": order_part.id,
        "part": {"id": part.id, "name": part.name, "sku": part.sku},
        "quantity": order_part.quantity,
        "unit_sale_price": order_part.unit_sale_price,
        "status": order_part.status,
        "requested_by": order_part.requested_by,
        "decided_by": order_part.decided_by,
        "decided_at": order_part.decided_at,
        "decision_comment": order_part.decision_comment,
    }
    if user.role != Role.master:
        payload["unit_purchase_price"] = order_part.unit_purchase_price
    return payload


def order_card(db: Session, order: RepairOrder, user: User) -> dict:
    client = db.get(Client, order.client_id)
    device = db.get(Device, order.device_id)
    totals = compute_totals(db, order)

    work_rows = db.execute(
        select(RepairWork, User)
        .join(User, User.id == RepairWork.executor_id)
        .where(RepairWork.order_id == order.id)
        .order_by(RepairWork.performed_at)
    ).all()
    works = [
        {
            "id": work.id,
            "order_id": work.order_id,
            "title": work.title,
            "description": work.description,
            "executor": {"id": executor.id, "full_name": executor.full_name},
            "performed_at": work.performed_at,
            "cost": work.cost,
            "comment": work.comment,
            "created_at": work.created_at,
        }
        for work, executor in work_rows
    ]

    part_rows = db.execute(
        select(OrderPart, Part)
        .join(Part, Part.id == OrderPart.part_id)
        .where(OrderPart.order_id == order.id)
        .order_by(OrderPart.created_at)
    ).all()
    parts = [_part_payload(part, order_part, user) for order_part, part in part_rows]

    diagnostics_count = (
        db.scalar(
            select(func.count(Diagnostic.id)).where(Diagnostic.order_id == order.id)
        )
        or 0
    )

    card = {
        "id": order.id,
        "number": order.number,
        "created_at": order.created_at,
        "status": order.status,
        "client": {
            "id": client.id,
            "full_name": client.full_name,
            "phone": client.phone,
        },
        "device": {
            "id": device.id,
            "type": device.type,
            "brand": device.brand,
            "model": device.model,
            "serial_number": device.serial_number,
        },
        "reported_problem": order.reported_problem,
        "intake_condition": order.intake_condition,
        "accessories": order.accessories,
        "accepted_at": order.accepted_at,
        "completed_at": order.completed_at,
        "issued_at": order.issued_at,
        "cancel_reason": order.cancel_reason,
        "masters": _masters_payload(db, order),
        "available_transitions": status_machine.available_transitions(
            db, order, user
        ),
        "diagnostics_count": int(diagnostics_count),
        "works": works,
        "parts": parts,
        "finance": None,
    }
    if user.role != Role.master:
        card["finance"] = {
            "works_total": totals.works_total,
            "parts_total": totals.parts_total,
            "current_total": totals.current_total,
            "approved_total": totals.approved_total,
            "payments_total": totals.payments_total,
            "refunds_total": totals.refunds_total,
            "paid_total": totals.paid_total,
            "purchase_cost": totals.purchase_cost,
            "balance": totals.balance,
            "margin": totals.margin,
            "payment_state": totals.payment_state,
        }
    return card


def order_history(db: Session, order: RepairOrder) -> list[dict]:
    rows = db.execute(
        select(OrderStatusHistory, User)
        .join(User, User.id == OrderStatusHistory.changed_by)
        .where(OrderStatusHistory.order_id == order.id)
        .order_by(OrderStatusHistory.created_at, OrderStatusHistory.id)
    ).all()
    return [
        {
            "from_status": entry.from_status,
            "to_status": entry.to_status,
            "comment": entry.comment,
            "created_at": entry.created_at,
            "changed_by": {"id": author.id, "full_name": author.full_name},
        }
        for entry, author in rows
    ]


def transition_order(
    db: Session,
    order: RepairOrder,
    to_status,
    actor: User,
    comment: str | None,
) -> RepairOrder:
    return status_machine.transition(db, order, to_status, actor, comment)


def assign_masters(
    db: Session, order: RepairOrder, master_ids: list[int], actor: User
) -> RepairOrder:
    unique_ids = list(dict.fromkeys(master_ids))
    masters = [ensure_master_role(db, master_id) for master_id in unique_ids]
    for master in masters:
        existing = db.scalar(
            select(OrderAssignment.id).where(
                OrderAssignment.order_id == order.id,
                OrderAssignment.master_id == master.id,
                OrderAssignment.unassigned_at.is_(None),
            )
        )
        if existing is not None:
            continue
        db.add(
            OrderAssignment(
                order_id=order.id, master_id=master.id, assigned_by=actor.id
            )
        )
        audit.log(
            db,
            actor,
            "order.master_assigned",
            "order",
            order.id,
            f"Мастер {master.full_name} назначен на заявку {order.number}",
            {"master_id": master.id},
        )
    db.commit()
    db.refresh(order)
    return order


def unassign_master(
    db: Session, order: RepairOrder, assignment_id: int, actor: User
) -> None:
    assignment = db.get(OrderAssignment, assignment_id)
    if (
        assignment is None
        or assignment.order_id != order.id
        or assignment.unassigned_at is not None
    ):
        raise NotFound("not_found", "Назначение не найдено")

    assignment.unassigned_at = datetime.now(UTC)
    assignee = db.get(User, assignment.master_id)
    audit.log(
        db,
        actor,
        "order.master_unassigned",
        "order",
        order.id,
        f"Мастер {assignee.full_name if assignee else assignment.master_id} снят с заявки",
        {"master_id": assignment.master_id, "assignment_id": assignment.id},
    )
    db.commit()
    db.refresh(order)


def reopen_order(
    db: Session, order: RepairOrder, reason: str, actor: User
) -> RepairOrder:
    locked = db.scalar(
        select(RepairOrder)
        .where(RepairOrder.id == order.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if locked is None:
        raise NotFound("not_found", "Заявка не найдена")
    order = locked
    if order.status not in (OrderStatus.issued, OrderStatus.cancelled):
        raise Conflict(
            "reopen_not_allowed",
            "Повторно открыть можно только выданную или отменённую заявку",
        )

    from_status = order.status
    order.status = OrderStatus.in_repair
    order.issued_at = None
    order.completed_at = None
    order.cancel_reason = None
    order.updated_at = datetime.now(UTC)
    add_history(db, order, from_status, OrderStatus.in_repair, actor, reason)
    audit.log(
        db,
        actor,
        "order.reopened",
        "order",
        order.id,
        f"Заявка {order.number} повторно открыта",
        {"from_status": from_status.value, "reason": reason},
    )
    db.commit()
    db.refresh(order)
    return order
