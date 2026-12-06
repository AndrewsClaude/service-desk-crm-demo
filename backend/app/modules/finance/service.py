from datetime import datetime, UTC
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.db.models.order import RepairOrder
from app.modules.audit import service as audit
from app.db.models.payment import Payment
from app.db.models.refund import Refund
from app.db.models.user import User
from app.modules.finance import schemas
from app.modules.finance.totals import compute_totals
from app.modules.inventory.schemas import UserRef


def get_order(db: Session, order_id: int) -> RepairOrder:
    order = db.get(RepairOrder, order_id)
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    return order


def finance(db: Session, order_id: int, actor: User) -> schemas.FinanceOut:
    if actor.role.value == "master":
        raise Forbidden("forbidden", "Недостаточно прав")
    order = get_order(db, order_id)
    totals = compute_totals(db, order)
    return schemas.FinanceOut(
        works_total=totals.works_total,
        parts_total=totals.parts_total,
        current_total=totals.current_total,
        approved_total=totals.approved_total,
        payments_total=totals.payments_total,
        refunds_total=totals.refunds_total,
        paid_total=totals.paid_total,
        purchase_cost=totals.purchase_cost,
        balance=totals.balance,
        margin=totals.margin,
        payment_state=totals.payment_state,
    )


def user_ref(db: Session, user_id: int) -> UserRef:
    user = db.get(User, user_id)
    return UserRef(id=user.id, full_name=user.full_name)


def refund_view(db: Session, refund: Refund) -> schemas.RefundOut:
    return schemas.RefundOut(
        id=refund.id,
        payment_id=refund.payment_id,
        amount=refund.amount,
        reason=refund.reason,
        created_by=user_ref(db, refund.created_by),
        created_at=refund.created_at,
    )


def payment_view(db: Session, payment: Payment) -> schemas.PaymentOut:
    refunds = list(
        db.scalars(
            select(Refund)
            .where(Refund.payment_id == payment.id)
            .order_by(Refund.created_at, Refund.id)
        )
    )
    return schemas.PaymentOut(
        id=payment.id,
        amount=payment.amount,
        method=payment.method,
        paid_at=payment.paid_at,
        created_by=user_ref(db, payment.created_by),
        comment=payment.comment,
        created_at=payment.created_at,
        refunds=[refund_view(db, row) for row in refunds],
    )


def list_payments(
    db: Session, order_id: int, actor: User
) -> tuple[list[Payment], int]:
    get_order(db, order_id)
    total = db.scalar(
        select(func.count(Payment.id)).where(Payment.order_id == order_id)
    ) or 0
    rows = list(
        db.scalars(
            select(Payment)
            .where(Payment.order_id == order_id)
            .order_by(Payment.paid_at.desc(), Payment.id.desc())
        )
    )
    return rows, int(total)


def list_refunds(
    db: Session, order_id: int, actor: User
) -> tuple[list[Refund], int]:
    get_order(db, order_id)
    total = db.scalar(
        select(func.count(Refund.id)).where(Refund.order_id == order_id)
    ) or 0
    rows = list(
        db.scalars(
            select(Refund)
            .where(Refund.order_id == order_id)
            .order_by(Refund.created_at.desc(), Refund.id.desc())
        )
    )
    return rows, int(total)


def add_payment(
    db: Session,
    order_id: int,
    payload: schemas.PaymentCreate,
    actor: User,
) -> Payment:
    if actor.role.value == "master":
        raise Forbidden("forbidden", "Недостаточно прав")
    order = db.scalar(
        select(RepairOrder)
        .where(RepairOrder.id == order_id)
        .with_for_update()
    )
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    totals = compute_totals(db, order)
    if totals.approved_total is None:
        raise Conflict(
            "estimate_required", "Сначала утвердите стоимость ремонта"
        )
    available = totals.approved_total - totals.paid_total
    if payload.amount > available:
        raise BadRequest(
            "amount_exceeds_balance",
            "Сумма превышает остаток",
            {"available": str(available)},
        )
    payment = Payment(
        order_id=order.id,
        amount=payload.amount,
        method=payload.method,
        paid_at=payload.paid_at or now(),
        created_by=actor.id,
        comment=payload.comment,
    )
    db.add(payment)
    db.flush()
    audit.log(
        db,
        actor,
        "payment.created",
        "payment",
        payment.id,
        f"Платёж {payment.amount} по заявке {order.number}",
    )
    db.commit()
    db.refresh(payment)
    return payment


def add_refund(
    db: Session,
    payment_id: int,
    payload: schemas.RefundCreate,
    actor: User,
) -> Refund:
    if actor.role.value == "master":
        raise Forbidden("forbidden", "Недостаточно прав")
    payment = db.scalar(
        select(Payment).where(Payment.id == payment_id).with_for_update()
    )
    if payment is None:
        raise NotFound("not_found", "Платёж не найден")
    refunded = db.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0)).where(
            Refund.payment_id == payment.id
        )
    )
    refunded = Decimal(str(refunded or 0))
    available = payment.amount - refunded
    if payload.amount > available:
        raise Conflict(
            "refund_exceeds_payment",
            "Возврат превышает остаток платежа",
            {"available": str(available)},
        )
    refund = Refund(
        payment_id=payment.id,
        order_id=payment.order_id,
        amount=payload.amount,
        reason=payload.reason,
        created_by=actor.id,
    )
    db.add(refund)
    db.flush()
    audit.log(
        db,
        actor,
        "refund.created",
        "refund",
        refund.id,
        f"Возврат {refund.amount} по платежу {payment.id}",
    )
    db.commit()
    db.refresh(refund)
    return refund


def now() -> datetime:
    return datetime.now(UTC)
