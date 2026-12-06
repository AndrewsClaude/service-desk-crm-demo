from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.enums import OrderPartStatus
from app.db.models.order import RepairOrder
from app.db.models.order_part import OrderPart
from app.db.models.payment import Payment
from app.db.models.refund import Refund
from app.db.models.repair_work import RepairWork

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Totals:
    works_total: Decimal
    parts_total: Decimal
    current_total: Decimal
    approved_total: Decimal | None
    payments_total: Decimal
    refunds_total: Decimal
    paid_total: Decimal
    purchase_cost: Decimal
    balance: Decimal | None
    margin: Decimal | None
    payment_state: str


def _decimal(value) -> Decimal:
    return Decimal(str(value or 0))


def _works_total(db: Session, order: RepairOrder) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(RepairWork.cost), 0)).where(
            RepairWork.order_id == order.id
        )
    )
    return _decimal(total)


def _parts_totals(db: Session, order: RepairOrder) -> tuple[Decimal, Decimal]:
    row = db.execute(
        select(
            func.coalesce(
                func.sum(OrderPart.quantity * OrderPart.unit_sale_price), 0
            ),
            func.coalesce(
                func.sum(OrderPart.quantity * OrderPart.unit_purchase_price), 0
            ),
        ).where(
            OrderPart.order_id == order.id,
            OrderPart.status == OrderPartStatus.approved,
        )
    ).one()
    return _decimal(row[0]), _decimal(row[1])


def _money_total(db: Session, model, order: RepairOrder) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(model.amount), 0)).where(
            model.order_id == order.id
        )
    )
    return _decimal(total)


def compute_totals(db: Session, order: RepairOrder) -> Totals:
    works_total = _works_total(db, order)
    parts_total, purchase_cost = _parts_totals(db, order)
    payments_total = _money_total(db, Payment, order)
    refunds_total = _money_total(db, Refund, order)
    paid_total = payments_total - refunds_total
    current_total = works_total + parts_total
    approved_total = order.approved_total
    balance = approved_total - paid_total if approved_total is not None else None
    margin = (approved_total if approved_total is not None else current_total) - purchase_cost

    if paid_total <= ZERO:
        payment_state = "unpaid"
    elif approved_total is not None and paid_total >= approved_total:
        payment_state = "paid"
    else:
        payment_state = "partial"

    return Totals(
        works_total=works_total,
        parts_total=parts_total,
        current_total=current_total,
        approved_total=approved_total,
        payments_total=payments_total,
        refunds_total=refunds_total,
        paid_total=paid_total,
        purchase_cost=purchase_cost,
        balance=balance,
        margin=margin,
        payment_state=payment_state,
    )
