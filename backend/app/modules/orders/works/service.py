from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import assert_order_access, ensure_master_role
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.db.enums import OrderStatus, Role
from app.db.models.order import RepairOrder
from app.db.models.repair_work import RepairWork
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.estimates.service import invalidate_estimates
from app.modules.orders.works.schemas import WorkCreate, WorkUpdate

CLOSED_STATUSES = {OrderStatus.ready, OrderStatus.issued, OrderStatus.cancelled}


def _ensure_open(order: RepairOrder) -> None:
    if order.status in CLOSED_STATUSES:
        raise Conflict(
            "invalid_transition",
            "После перевода заявки в «Готово» работы не изменяются",
        )


def list_works(db: Session, order: RepairOrder, user: User) -> list[tuple[RepairWork, User]]:
    assert_order_access(order, user)
    rows = db.execute(
        select(RepairWork, User)
        .join(User, User.id == RepairWork.executor_id)
        .where(RepairWork.order_id == order.id)
        .order_by(RepairWork.performed_at, RepairWork.id)
    ).all()
    return [(work, executor) for work, executor in rows]


def add_work(
    db: Session, order: RepairOrder, actor: User, payload: WorkCreate
) -> tuple[RepairWork, User]:
    order = db.scalar(
        select(RepairOrder)
        .where(RepairOrder.id == order.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    _ensure_open(order)

    if actor.role == Role.master:
        assert_order_access(order, actor)
        executor_id = payload.executor_id or actor.id
        if executor_id != actor.id:
            raise Forbidden("forbidden", "Мастер может добавлять только свои работы")
    else:
        if payload.executor_id is None:
            raise BadRequest("invalid_master", "Выберите исполнителя работы")
        executor_id = payload.executor_id

    executor = ensure_master_role(db, executor_id)
    work = RepairWork(
        order_id=order.id,
        title=payload.title,
        description=payload.description,
        executor_id=executor.id,
        performed_at=payload.performed_at or datetime.now(UTC),
        cost=payload.cost,
        comment=payload.comment,
    )
    db.add(work)
    db.flush()
    invalidate_estimates(db, order, actor)
    audit.log(
        db,
        actor,
        "work.created",
        "order",
        order.id,
        f"По заявке {order.number} добавлена работа «{work.title}»",
        {"work_id": work.id, "executor_id": executor.id},
    )
    db.commit()
    db.refresh(work)
    return work, executor


def _load(db: Session, work_id: int) -> tuple[RepairWork, RepairOrder]:
    work = db.get(RepairWork, work_id)
    if work is None:
        raise NotFound("work_not_found", "Работа не найдена")
    order = db.scalar(
        select(RepairOrder)
        .where(RepairOrder.id == work.order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    return work, order


def update_work(
    db: Session, work_id: int, payload: WorkUpdate, actor: User
) -> tuple[RepairWork, User]:
    work, order = _load(db, work_id)
    _ensure_open(order)

    if actor.role == Role.master:
        assert_order_access(order, actor)
        if work.executor_id != actor.id:
            raise Forbidden("forbidden", "Можно изменять только свои работы")

    cost_changed = payload.cost is not None and payload.cost != work.cost
    for field in ("title", "description", "performed_at", "cost", "comment"):
        value = getattr(payload, field)
        if value is not None:
            setattr(work, field, value)

    if cost_changed:
        invalidate_estimates(db, order, actor)

    executor = db.get(User, work.executor_id)
    audit.log(
        db,
        actor,
        "work.updated",
        "order",
        order.id,
        f"Изменена работа «{work.title}» по заявке {order.number}",
        {"work_id": work.id},
    )
    db.commit()
    db.refresh(work)
    return work, executor
