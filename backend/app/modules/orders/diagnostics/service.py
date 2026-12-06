from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import assert_order_access
from app.core.errors import Conflict, NotFound
from app.db.enums import OrderStatus, Role
from app.db.models.diagnostic import Diagnostic
from app.db.models.order import RepairOrder
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.orders.diagnostics.schemas import DiagnosticCreate

CLOSED_STATUSES = {OrderStatus.ready, OrderStatus.issued, OrderStatus.cancelled}


def _ensure_open(order: RepairOrder) -> None:
    if order.status in CLOSED_STATUSES:
        raise Conflict(
            "invalid_transition",
            "После перевода заявки в «Готово» диагностика не добавляется",
        )


def list_diagnostics(
    db: Session, order: RepairOrder, user: User
) -> list[Diagnostic]:
    assert_order_access(order, user)
    return list(
        db.scalars(
            select(Diagnostic)
            .where(Diagnostic.order_id == order.id)
            .order_by(Diagnostic.created_at, Diagnostic.id)
        ).all()
    )


def add_diagnostic(
    db: Session, order: RepairOrder, author: User, payload: DiagnosticCreate
) -> Diagnostic:
    _ensure_open(order)
    if author.role == Role.master:
        assert_order_access(order, author)

    diagnostic = Diagnostic(
        order_id=order.id,
        author_id=author.id,
        description=payload.description,
        findings=payload.findings,
        proposed_works=payload.proposed_works,
        needed_parts=payload.needed_parts,
        estimated_cost=payload.estimated_cost,
    )
    db.add(diagnostic)
    db.flush()
    audit.log(
        db,
        author,
        "diagnostic.created",
        "order",
        order.id,
        f"Добавлена диагностика по заявке {order.number}",
        {"diagnostic_id": diagnostic.id},
    )
    db.commit()
    db.refresh(diagnostic)
    return diagnostic
