from dataclasses import replace
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.db.models.order import RepairOrder
from app.modules.orders.totals import Totals
from app.modules.orders.totals import compute_totals as _compute_totals

TWO_PLACES = Decimal("0.01")


def _money(value: Decimal | None) -> Decimal | None:
    if value is None:
        return None
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def compute_totals(db: Session, order: RepairOrder) -> Totals:
    totals = _compute_totals(db, order)
    return replace(
        totals,
        works_total=_money(totals.works_total),
        parts_total=_money(totals.parts_total),
        current_total=_money(totals.current_total),
        approved_total=_money(totals.approved_total),
        payments_total=_money(totals.payments_total),
        refunds_total=_money(totals.refunds_total),
        paid_total=_money(totals.paid_total),
        purchase_cost=_money(totals.purchase_cost),
        balance=_money(totals.balance),
        margin=_money(totals.margin),
    )
