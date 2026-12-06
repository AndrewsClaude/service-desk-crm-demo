from datetime import datetime, UTC
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.deps import assert_order_access
from app.core.errors import BadRequest, Conflict, NotFound
from app.db.enums import EstimateStatus, OrderStatus
from app.db.models.cost_estimate import CostEstimate
from app.db.models.order import RepairOrder
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.estimates import schemas
from app.modules.inventory.schemas import UserRef
from app.modules.orders.status_machine import pending_parts_count
from app.modules.orders.totals import compute_totals

ZERO = Decimal("0.00")
BLOCKED = {OrderStatus.ready, OrderStatus.issued, OrderStatus.cancelled}


def _now() -> datetime:
    return datetime.now(UTC)


def _order(
    db: Session, order_id: int, actor: User, *, lock: bool = False
) -> RepairOrder:
    stmt = select(RepairOrder).where(RepairOrder.id == order_id)
    if lock:
        stmt = stmt.with_for_update().execution_options(
            populate_existing=True
        )
    order = db.scalar(stmt)
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    assert_order_access(order, actor)
    return order


def _ref(db: Session, user_id: int | None) -> UserRef | None:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    return UserRef(id=user.id, full_name=user.full_name)


def view(db: Session, estimate: CostEstimate) -> schemas.EstimateOut:
    proposed = _ref(db, estimate.proposed_by)
    decided = _ref(db, estimate.decided_by)
    assert proposed is not None
    return schemas.EstimateOut(
        id=estimate.id,
        status=estimate.status,
        works_total=estimate.works_total,
        parts_total=estimate.parts_total,
        total=estimate.total,
        comment=estimate.comment,
        proposed_by=proposed,
        decided_by=decided,
        decided_at=estimate.decided_at,
        decision_comment=estimate.decision_comment,
        created_at=estimate.created_at,
    )


def _locked_estimate(
    db: Session, estimate_id: int
) -> tuple[CostEstimate, RepairOrder]:
    estimate = db.get(CostEstimate, estimate_id)
    if estimate is None:
        raise NotFound("not_found", "Оценка не найдена")
    order = db.scalar(
        select(RepairOrder)
        .where(RepairOrder.id == estimate.order_id)
        .with_for_update()
    )
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    estimate = db.scalar(
        select(CostEstimate)
        .where(CostEstimate.id == estimate_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return estimate, order


def invalidate_estimates(db: Session, order: RepairOrder, actor: User) -> bool:
    open_estimates = list(
        db.scalars(
            select(CostEstimate)
            .where(
                CostEstimate.order_id == order.id,
                CostEstimate.status.in_(
                    (EstimateStatus.pending, EstimateStatus.approved)
                ),
            )
            .with_for_update()
        )
    )
    if not open_estimates and order.approved_total is None:
        return False
    for estimate in open_estimates:
        estimate.status = EstimateStatus.superseded
        audit.log(
            db,
            actor,
            "estimate.superseded",
            "estimate",
            estimate.id,
            f"Смета устарела: изменился состав заявки {order.number}",
        )
    order.approved_total = None
    order.updated_at = _now()
    return True


def propose_estimate(
    db: Session, order_id: int, actor: User, comment: str | None
) -> CostEstimate:
    order = _order(db, order_id, actor, lock=True)
    if order.status in BLOCKED:
        raise Conflict("invalid_transition", "Заявка уже закрыта")
    if pending_parts_count(db, order):
        raise Conflict(
            "pending_parts",
            "Сначала подтвердите или отклоните запросы запчастей",
        )
    totals = compute_totals(db, order)
    if totals.current_total <= ZERO:
        raise BadRequest(
            "no_works_and_parts", "Нет работ и утверждённых деталей для оценки"
        )
    estimate = CostEstimate(
        order_id=order_id,
        proposed_by=actor.id,
        works_total=totals.works_total,
        parts_total=totals.parts_total,
        total=totals.current_total,
        comment=comment,
    )
    db.add(estimate)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict(
            "estimate_pending_exists", "На заявке уже есть ожидающая оценка"
        ) from exc
    audit.log(
        db,
        actor,
        "estimate.proposed",
        "estimate",
        estimate.id,
        f"Предложена стоимость {totals.current_total}",
    )
    db.commit()
    db.refresh(estimate)
    return estimate


def list_estimates(
    db: Session, order_id: int, actor: User
) -> list[CostEstimate]:
    _order(db, order_id, actor)
    return list(
        db.scalars(
            select(CostEstimate)
            .where(CostEstimate.order_id == order_id)
            .order_by(CostEstimate.created_at.desc(), CostEstimate.id.desc())
        )
    )


def approve_estimate(
    db: Session, estimate_id: int, actor: User, comment: str | None
) -> CostEstimate:
    estimate, order = _locked_estimate(db, estimate_id)
    if estimate.status == EstimateStatus.approved:
        db.commit()
        db.refresh(estimate)
        return estimate
    if estimate.status != EstimateStatus.pending:
        raise Conflict("invalid_transition", "Оценка уже обработана")
    if order.status in BLOCKED:
        raise Conflict("invalid_transition", "Заявка уже закрыта")
    totals = compute_totals(db, order)
    if totals.current_total != estimate.total:
        raise Conflict(
            "estimate_stale",
            "Состав работ или деталей изменился — предложите стоимость заново",
        )
    if totals.paid_total > totals.current_total:
        raise Conflict(
            "refund_required",
            "Оплачено больше новой суммы — оформите возврат",
        )
    estimate.status = EstimateStatus.approved
    estimate.works_total = totals.works_total
    estimate.parts_total = totals.parts_total
    estimate.total = totals.current_total
    estimate.decided_by = actor.id
    estimate.decided_at = _now()
    estimate.decision_comment = comment
    order.approved_total = totals.current_total
    order.updated_at = _now()
    audit.log(
        db,
        actor,
        "estimate.approved",
        "estimate",
        estimate.id,
        f"Утверждена стоимость {estimate.total}",
    )
    db.commit()
    db.refresh(estimate)
    return estimate


def reject_estimate(
    db: Session, estimate_id: int, actor: User, comment: str
) -> CostEstimate:
    estimate, order = _locked_estimate(db, estimate_id)
    if order.status in BLOCKED:
        raise Conflict("invalid_transition", "Заявка уже закрыта")
    if estimate.status != EstimateStatus.pending:
        raise Conflict("invalid_transition", "Оценка уже обработана")
    estimate.status = EstimateStatus.rejected
    estimate.decided_by = actor.id
    estimate.decided_at = _now()
    estimate.decision_comment = comment
    audit.log(
        db,
        actor,
        "estimate.rejected",
        "estimate",
        estimate.id,
        "Оценка отклонена",
    )
    db.commit()
    db.refresh(estimate)
    return estimate
