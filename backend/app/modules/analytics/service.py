from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import assert_order_access
from app.core.errors import AppError, Forbidden
from app.db.enums import OrderStatus, Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.payment import Payment
from app.db.models.refund import Refund
from app.db.models.repair_work import RepairWork
from app.db.models.user import User
from app.modules.finance.totals import compute_totals
from app.modules.orders import schemas as order_schemas

ATTENTION_ESTIMATE_DAYS = 3
ATTENTION_PARTS_DAYS = 7
RECENT_LIMIT = 10
ATTENTION_LIMIT = 20


def _period(date_from: date | None, date_to: date | None) -> tuple[date, date]:
    end = date_to or date.today()
    start = date_from or end - timedelta(days=30)
    if start > end:
        raise AppError(
            "invalid_period",
            "Начало периода позже окончания",
            status_code=422,
        )
    return start, end


def _from_datetime(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=UTC)


def _to_datetime(value: date) -> datetime:
    return datetime.combine(value + timedelta(days=1), time.min, tzinfo=UTC)


def _money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _assigned_order_ids(master_id: int):
    return select(OrderAssignment.order_id).where(
        OrderAssignment.master_id == master_id,
        OrderAssignment.unassigned_at.is_(None),
    )


def _orders_for(user: User):
    statement = select(RepairOrder)
    if user.role == Role.master:
        statement = statement.where(RepairOrder.id.in_(_assigned_order_ids(user.id)))
    return statement


def _order_view(db: Session, order: RepairOrder) -> dict:
    client = db.get(Client, order.client_id)
    device = db.get(Device, order.device_id)
    return {
        "id": order.id,
        "number": order.number,
        "status": order.status.value,
        "created_at": order.created_at,
        "client_name": client.full_name if client else "",
        "device_name": f"{device.brand} {device.model}" if device else "",
    }


def _revenue(db: Session, start: date, end: date) -> Decimal:
    paid_start, paid_end = _from_datetime(start), _to_datetime(end)
    payments = db.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.paid_at >= paid_start, Payment.paid_at < paid_end
        )
    )
    refunds = db.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0)).where(
            Refund.created_at >= paid_start, Refund.created_at < paid_end
        )
    )
    return _money(payments) - _money(refunds)


def revenue_view(db: Session, date_from: date | None, date_to: date | None, user: User) -> dict:
    if user.role == Role.master:
        raise Forbidden("forbidden", "Недостаточно прав")
    start, end = _period(date_from, date_to)
    payments = db.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.paid_at >= _from_datetime(start),
            Payment.paid_at < _to_datetime(end),
        )
    )
    refunds = db.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0)).where(
            Refund.created_at >= _from_datetime(start),
            Refund.created_at < _to_datetime(end),
        )
    )
    return {
        "date_from": start,
        "date_to": end,
        "payments_total": _money(payments),
        "refunds_total": _money(refunds),
        "revenue": _money(payments) - _money(refunds),
    }


def _attention(db: Session, orders: list[RepairOrder]) -> list[dict]:
    now = datetime.now(UTC)
    result = []
    for order in orders:
        if len(result) >= ATTENTION_LIMIT:
            break
        anchor = order.updated_at or order.created_at
        age = now - anchor
        if (
            order.status == OrderStatus.estimate_pending
            and age > timedelta(days=ATTENTION_ESTIMATE_DAYS)
        ) or (
            order.status == OrderStatus.waiting_parts
            and age > timedelta(days=ATTENTION_PARTS_DAYS)
        ):
            result.append(_order_view(db, order))
            continue
        if order.status == OrderStatus.issued:
            totals = compute_totals(db, order)
            if totals.balance is not None and totals.balance > 0:
                result.append(_order_view(db, order))
    return result


def summary(db: Session, date_from: date | None, date_to: date | None, user: User) -> dict:
    start, end = _period(date_from, date_to)
    start_dt, end_dt = _from_datetime(start), _to_datetime(end)
    orders = list(
        db.scalars(
            _orders_for(user).order_by(RepairOrder.created_at.desc())
        ).all()
    )
    period_orders = [
        order for order in orders if start_dt <= order.created_at < end_dt
    ]
    by_status = {status.value: 0 for status in OrderStatus}
    for order in period_orders:
        by_status[order.status.value] += 1
    completed = sum(
        1
        for order in orders
        if order.issued_at is not None and start_dt <= order.issued_at < end_dt
    )
    body = {
        "date_from": start,
        "date_to": end,
        "orders_by_status": by_status,
        "created_count": len(period_orders),
        "completed_count": completed,
        "recent_orders": [_order_view(db, order) for order in orders[:RECENT_LIMIT]],
        "attention_orders": _attention(db, orders),
    }
    if user.role != Role.master:
        body["revenue"] = _revenue(db, start, end)
    return body


def orders_by_status(
    db: Session, date_from: date | None, date_to: date | None, user: User
) -> dict:
    return {
        "items": summary(db, date_from, date_to, user)["orders_by_status"],
    }


def master_load(
    db: Session,
    period: date | None,
    user: User,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[dict]:
    if date_from is not None or date_to is not None:
        start, end = _period(date_from, date_to)
    else:
        end = period or date.today()
        start = end - timedelta(days=30)
    masters = db.scalars(
        select(User).where(User.role == Role.master, User.is_active.is_(True))
    ).all()
    if user.role == Role.master:
        masters = [master for master in masters if master.id == user.id]
    rows = []
    total_active = 0
    for master in masters:
        active_orders = db.scalar(
            select(func.count(OrderAssignment.id))
            .join(RepairOrder, RepairOrder.id == OrderAssignment.order_id)
            .where(
                OrderAssignment.master_id == master.id,
                OrderAssignment.unassigned_at.is_(None),
                RepairOrder.status.not_in(
                    [OrderStatus.issued, OrderStatus.cancelled]
                ),
            )
        ) or 0
        works_count = db.scalar(
            select(func.count(RepairWork.id)).where(
                RepairWork.executor_id == master.id,
                RepairWork.performed_at >= _from_datetime(start),
                RepairWork.performed_at < _to_datetime(end),
            )
        ) or 0
        rows.append(
            {
                "master_id": master.id,
                "name": master.full_name,
                "active_orders": active_orders,
                "works_count": works_count,
            }
        )
        total_active += active_orders
    for row in rows:
        row["share"] = (
            (Decimal(row["active_orders"]) / Decimal(total_active)).quantize(
                Decimal("0.0001")
            )
            if total_active
            else Decimal("0.0000")
        )
    return rows
