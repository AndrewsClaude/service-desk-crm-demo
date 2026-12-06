from datetime import datetime, UTC
from decimal import Decimal

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import assert_order_access, require_roles
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.db.enums import OrderPartStatus, OrderStatus, Role, StockMovementType
from app.db.models.order import RepairOrder
from app.db.models.order_part import OrderPart
from app.db.models.part import Part
from app.db.models.stock_movement import StockMovement
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.estimates.service import invalidate_estimates
from app.modules.inventory import schemas

router = APIRouter(prefix="/orders/{order_id}/parts", tags=["inventory"])

BLOCKED_STATUSES = {
    OrderStatus.ready,
    OrderStatus.issued,
    OrderStatus.cancelled,
}


class OrderPartCreate(schemas.BaseModel):
    part_id: int
    quantity: Annotated[int, Field(gt=0)]


class OrderPartDecision(schemas.BaseModel):
    reason: str | None = None
    comment: str | None = None


class PartShort(schemas.BaseModel):
    id: int
    name: str
    sku: str


class OrderPartOut(schemas.BaseModel):
    id: int
    part: PartShort
    quantity: int
    unit_sale_price: Decimal
    status: OrderPartStatus
    requested_by: schemas.UserRef
    decided_by: schemas.UserRef | None = None
    decided_at: datetime | None = None
    decision_comment: str | None = None
    created_at: datetime


class OrderPartListResponse(schemas.BaseModel):
    items: list[OrderPartOut]


def _now() -> datetime:
    return datetime.now(UTC)


def _get_order(db: Session, order_id: int, actor: User) -> RepairOrder:
    order = db.get(RepairOrder, order_id)
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    assert_order_access(order, actor)
    return order


def _get_open_order(db: Session, order_id: int, actor: User) -> RepairOrder:
    order = db.scalar(
        select(RepairOrder)
        .where(RepairOrder.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    assert_order_access(order, actor)
    if order.status in BLOCKED_STATUSES:
        raise Conflict("invalid_transition", "Заявка уже закрыта")
    return order


def _user_ref(db: Session, user_id: int | None) -> schemas.UserRef | None:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    return schemas.UserRef(id=user.id, full_name=user.full_name)


def view(db: Session, order_part: OrderPart) -> OrderPartOut:
    part = db.get(Part, order_part.part_id)
    requested = _user_ref(db, order_part.requested_by)
    decided = _user_ref(db, order_part.decided_by)
    assert requested is not None
    return OrderPartOut(
        id=order_part.id,
        part=PartShort(id=part.id, name=part.name, sku=part.sku),
        quantity=order_part.quantity,
        unit_sale_price=order_part.unit_sale_price,
        status=order_part.status,
        requested_by=requested,
        decided_by=decided,
        decided_at=order_part.decided_at,
        decision_comment=order_part.decision_comment,
        created_at=order_part.created_at,
    )


def list_order_parts(
    db: Session, order_id: int, actor: User
) -> list[OrderPart]:
    _get_order(db, order_id, actor)
    return list(
        db.scalars(
            select(OrderPart)
            .where(OrderPart.order_id == order_id)
            .order_by(OrderPart.created_at, OrderPart.id)
        )
    )


def request_part(
    db: Session,
    order_id: int,
    part_id: int,
    quantity: int,
    actor: User,
) -> OrderPart:
    order = _get_order(db, order_id, actor)
    if order.status in BLOCKED_STATUSES:
        raise Conflict("invalid_transition", "Заявка уже закрыта")
    if quantity <= 0:
        raise BadRequest("validation_failed", "Количество должно быть больше нуля")
    part = db.get(Part, part_id)
    if part is None or not part.is_active:
        raise BadRequest("invalid_part", "Запчасть не найдена или снята с учёта")
    duplicate = db.scalar(
        select(OrderPart).where(
            OrderPart.order_id == order_id,
            OrderPart.part_id == part_id,
            OrderPart.status.in_(
                [OrderPartStatus.pending, OrderPartStatus.approved]
            ),
        )
    )
    if duplicate is not None:
        raise Conflict(
            "duplicate_active_part", "По этой запчасти уже есть активный запрос"
        )
    order_part = OrderPart(
        order_id=order_id,
        part_id=part_id,
        quantity=quantity,
        unit_sale_price=part.sale_price,
        unit_purchase_price=part.purchase_price,
        requested_by=actor.id,
    )
    db.add(order_part)
    db.flush()
    audit.log(
        db,
        actor,
        "order_part.requested",
        "order_part",
        order_part.id,
        f"Запрошена запчасть {part.sku} × {quantity}",
    )
    db.commit()
    db.refresh(order_part)
    return order_part


def approve_order_part(
    db: Session, order_id: int, order_part_id: int, actor: User
) -> OrderPart:
    if actor.role not in {Role.director, Role.manager}:
        raise Forbidden("forbidden", "Недостаточно прав")
    order = _get_open_order(db, order_id, actor)
    order_part = db.scalar(
        select(OrderPart)
        .where(OrderPart.id == order_part_id, OrderPart.order_id == order_id)
        .with_for_update()
    )
    if order_part is None:
        raise NotFound("not_found", "Запрос запчасти не найден")
    if order_part.status != OrderPartStatus.pending:
        raise Conflict(
            "invalid_transition", "Запрос уже обработан"
        )
    part = db.scalar(
        select(Part).where(Part.id == order_part.part_id).with_for_update()
    )
    if part is None:
        raise NotFound("not_found", "Запчасть не найдена")
    if part.quantity_on_hand < order_part.quantity:
        raise Conflict(
            "insufficient_stock",
            f"Недостаточно на складе: доступно {part.quantity_on_hand}",
            {"available": part.quantity_on_hand},
        )

    now = _now()
    changed = db.execute(
        update(OrderPart)
        .where(
            OrderPart.id == order_part.id,
            OrderPart.status == OrderPartStatus.pending,
        )
        .values(
            status=OrderPartStatus.approved,
            decided_by=actor.id,
            decided_at=now,
        )
        .returning(OrderPart.id)
    ).first()
    if changed is None:
        raise Conflict("invalid_transition", "Запрос уже обработан")

    part.quantity_on_hand -= order_part.quantity
    part.updated_at = now
    movement = StockMovement(
        part_id=part.id,
        type=StockMovementType.write_off,
        quantity_delta=-order_part.quantity,
        unit_purchase_price=order_part.unit_purchase_price,
        unit_sale_price=order_part.unit_sale_price,
        order_id=order_id,
        order_part_id=order_part.id,
        user_id=actor.id,
    )
    db.add(movement)
    invalidate_estimates(db, order, actor)
    audit.log(
        db,
        actor,
        "order_part.approved",
        "order_part",
        order_part.id,
        f"Списана запчасть {part.sku} × {order_part.quantity}",
    )
    db.commit()
    db.refresh(order_part)
    return order_part


def reject_order_part(
    db: Session,
    order_id: int,
    order_part_id: int,
    reason: str | None,
    actor: User,
) -> OrderPart:
    if actor.role not in {Role.director, Role.manager}:
        raise Forbidden("forbidden", "Недостаточно прав")
    _get_open_order(db, order_id, actor)
    order_part = db.scalar(
        select(OrderPart)
        .where(OrderPart.id == order_part_id, OrderPart.order_id == order_id)
        .with_for_update()
    )
    if order_part is None:
        raise NotFound("not_found", "Запрос запчасти не найден")
    if order_part.status != OrderPartStatus.pending:
        raise Conflict("invalid_transition", "Запрос уже обработан")
    order_part.status = OrderPartStatus.rejected
    order_part.decided_by = actor.id
    order_part.decided_at = _now()
    order_part.decision_comment = reason
    audit.log(
        db,
        actor,
        "order_part.rejected",
        "order_part",
        order_part.id,
        "Запрос запчасти отклонён",
    )
    db.commit()
    db.refresh(order_part)
    return order_part


def cancel_order_part(
    db: Session, order_id: int, order_part_id: int, actor: User
) -> OrderPart:
    _get_open_order(db, order_id, actor)
    order_part = db.scalar(
        select(OrderPart)
        .where(OrderPart.id == order_part_id, OrderPart.order_id == order_id)
        .with_for_update()
    )
    if order_part is None:
        raise NotFound("not_found", "Запрос запчасти не найден")
    if actor.role == Role.master and order_part.requested_by != actor.id:
        raise Forbidden("forbidden", "Недостаточно прав")
    if order_part.status != OrderPartStatus.pending:
        raise Conflict("invalid_transition", "Запрос уже обработан")
    order_part.status = OrderPartStatus.cancelled
    order_part.decided_by = actor.id
    order_part.decided_at = _now()
    audit.log(
        db,
        actor,
        "order_part.cancelled",
        "order_part",
        order_part.id,
        "Запрос запчасти отменён",
    )
    db.commit()
    db.refresh(order_part)
    return order_part


@router.get("", response_model=OrderPartListResponse)
def list_parts(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> OrderPartListResponse:
    return OrderPartListResponse(
        items=[view(db, row) for row in list_order_parts(db, order_id, actor)]
    )


@router.post("", response_model=OrderPartOut, status_code=201)
def create_part_request(
    order_id: int,
    payload: OrderPartCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> OrderPartOut:
    return view(
        db,
        request_part(
            db, order_id, payload.part_id, payload.quantity, actor
        ),
    )


@router.post("/{order_part_id}/approve", response_model=OrderPartOut)
def approve_part_request(
    order_id: int,
    order_part_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> OrderPartOut:
    return view(
        db, approve_order_part(db, order_id, order_part_id, actor)
    )


@router.post("/{order_part_id}/reject", response_model=OrderPartOut)
def reject_part_request(
    order_id: int,
    order_part_id: int,
    payload: OrderPartDecision,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> OrderPartOut:
    return view(
        db,
        reject_order_part(
            db, order_id, order_part_id, payload.reason, actor
        ),
    )


@router.post("/{order_part_id}/cancel", response_model=OrderPartOut)
def cancel_part_request(
    order_id: int,
    order_part_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> OrderPartOut:
    return view(
        db, cancel_order_part(db, order_id, order_part_id, actor)
    )
