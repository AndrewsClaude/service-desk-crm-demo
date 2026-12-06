from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, BadRequest, Conflict, Forbidden, NotFound
from app.db.enums import OrderPartStatus, OrderStatus, Role
from app.db.models.diagnostic import Diagnostic
from app.db.models.order import RepairOrder
from app.db.models.order_part import OrderPart
from app.db.models.repair_work import RepairWork
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.orders.history import add_history
from app.modules.orders.totals import compute_totals

MANAGER_ROLES = {Role.manager, Role.director}
REPAIR_ROLES = {Role.master, Role.manager, Role.director}

ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.new: {OrderStatus.accepted, OrderStatus.cancelled},
    OrderStatus.accepted: {OrderStatus.diagnostics, OrderStatus.cancelled},
    OrderStatus.diagnostics: {
        OrderStatus.estimate_pending,
        OrderStatus.waiting_parts,
        OrderStatus.cancelled,
    },
    OrderStatus.estimate_pending: {
        OrderStatus.waiting_parts,
        OrderStatus.in_repair,
        OrderStatus.cancelled,
    },
    OrderStatus.waiting_parts: {
        OrderStatus.estimate_pending,
        OrderStatus.in_repair,
        OrderStatus.cancelled,
    },
    OrderStatus.in_repair: {OrderStatus.ready, OrderStatus.cancelled},
    OrderStatus.ready: {OrderStatus.issued, OrderStatus.cancelled},
    OrderStatus.issued: set(),
    OrderStatus.cancelled: set(),
}

TRANSITION_ROLES: dict[tuple[OrderStatus, OrderStatus], set[Role]] = {
    (OrderStatus.new, OrderStatus.accepted): MANAGER_ROLES,
    (OrderStatus.accepted, OrderStatus.diagnostics): MANAGER_ROLES,
    (OrderStatus.diagnostics, OrderStatus.estimate_pending): REPAIR_ROLES,
    (OrderStatus.diagnostics, OrderStatus.waiting_parts): REPAIR_ROLES,
    (OrderStatus.estimate_pending, OrderStatus.waiting_parts): REPAIR_ROLES,
    (OrderStatus.waiting_parts, OrderStatus.estimate_pending): REPAIR_ROLES,
    (OrderStatus.estimate_pending, OrderStatus.in_repair): MANAGER_ROLES,
    (OrderStatus.waiting_parts, OrderStatus.in_repair): MANAGER_ROLES,
    (OrderStatus.in_repair, OrderStatus.ready): REPAIR_ROLES,
    (OrderStatus.ready, OrderStatus.issued): MANAGER_ROLES,
}


def _precondition(message: str) -> Conflict:
    return Conflict(
        "precondition_failed", message, details=[{"message": message}]
    )


def _count(db: Session, model, order: RepairOrder) -> int:
    return (
        db.scalar(
            select(func.count(model.id)).where(model.order_id == order.id)
        )
        or 0
    )


def pending_parts_count(db: Session, order: RepairOrder) -> int:
    return (
        db.scalar(
            select(func.count(OrderPart.id)).where(
                OrderPart.order_id == order.id,
                OrderPart.status == OrderPartStatus.pending,
            )
        )
        or 0
    )


def check_preconditions(db: Session, order: RepairOrder, to_status: OrderStatus) -> None:
    if to_status == OrderStatus.estimate_pending:
        if not _count(db, Diagnostic, order):
            raise _precondition("Добавьте хотя бы одну запись диагностики")

    if to_status == OrderStatus.waiting_parts:
        if not pending_parts_count(db, order):
            raise _precondition("Нет запросов запчастей в ожидании")

    if to_status == OrderStatus.in_repair:
        if order.approved_total is None:
            raise _precondition("Стоимость ремонта не утверждена")
        if pending_parts_count(db, order):
            raise _precondition("Есть необработанные запросы запчастей")

    if to_status == OrderStatus.ready:
        if not _count(db, RepairWork, order):
            raise _precondition("Добавьте хотя бы одну выполненную работу")
        if order.approved_total is None:
            raise _precondition("Стоимость ремонта не утверждена")
        if pending_parts_count(db, order):
            raise _precondition("Есть необработанные запросы запчастей")

    if to_status == OrderStatus.issued:
        totals = compute_totals(db, order)
        if totals.approved_total is None:
            raise _precondition("Стоимость ремонта не утверждена")
        if totals.paid_total < totals.approved_total:
            raise Conflict(
                "payment_required_for_issue",
                "Выдача возможна только после полной оплаты",
            )


def _assert_allowed(
    db: Session,
    order: RepairOrder,
    to_status: OrderStatus,
    user: User,
    comment: str | None,
) -> None:
    if to_status not in ALLOWED_TRANSITIONS[order.status]:
        raise Conflict(
            "invalid_transition",
            "Такой переход статуса не разрешён",
            details=[{"message": f"{order.status.value} → {to_status.value}"}],
        )

    roles = TRANSITION_ROLES.get(
        (order.status, to_status),
        MANAGER_ROLES if to_status == OrderStatus.cancelled else set(),
    )
    if not roles:
        raise Conflict("invalid_transition", "Такой переход статуса не разрешён")

    if user.role not in roles:
        raise Forbidden("forbidden", "Недостаточно прав для этого перехода")

    if to_status == OrderStatus.cancelled:
        totals = compute_totals(db, order)
        if totals.paid_total != 0:
            raise Conflict(
                "invalid_transition",
                "Нельзя отменить заявку с оплатой — сначала оформите возврат",
            )
        return

    check_preconditions(db, order, to_status)


def can_transition(
    db: Session, order: RepairOrder, to_status: OrderStatus, user: User
) -> bool:
    if order.status == to_status:
        return False
    try:
        _assert_allowed(db, order, to_status, user, None)
    except AppError:
        return False
    return True


def available_transitions(
    db: Session, order: RepairOrder, user: User
) -> list[OrderStatus]:
    return [
        status
        for status in OrderStatus
        if can_transition(db, order, status, user)
    ]


def transition(
    db: Session,
    order: RepairOrder,
    to_status: OrderStatus,
    actor: User,
    comment: str | None = None,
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
    if order.status == to_status:
        return order

    _assert_allowed(db, order, to_status, actor, comment)

    if to_status == OrderStatus.cancelled and not (comment or "").strip():
        raise BadRequest(
            "cancel_reason_required", "Укажите причину отмены заявки"
        )

    from_status = order.status
    now = datetime.now(UTC)
    order.status = to_status
    order.updated_at = now
    if to_status == OrderStatus.accepted:
        order.accepted_at = now
    elif to_status == OrderStatus.ready:
        order.completed_at = now
    elif to_status == OrderStatus.issued:
        order.issued_at = now
    elif to_status == OrderStatus.cancelled:
        order.cancel_reason = comment

    add_history(db, order, from_status, to_status, actor, comment)
    audit.log(
        db,
        actor,
        "order.status_changed",
        "order",
        order.id,
        f"Статус заявки {order.number}: {from_status.value} → {to_status.value}",
        {"from_status": from_status.value, "to_status": to_status.value},
    )
    db.commit()
    db.refresh(order)
    return order
