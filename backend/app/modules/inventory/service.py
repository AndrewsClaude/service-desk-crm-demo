from datetime import datetime, UTC
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.db.enums import Role, StockMovementType
from app.db.models.order_assignment import OrderAssignment
from app.db.models.part import Part
from app.db.models.stock_movement import StockMovement
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.inventory import schemas


def _now() -> datetime:
    return datetime.now(UTC)


def _by_sku(db: Session, sku: str) -> Part | None:
    return db.scalar(select(Part).where(Part.sku == sku))


def create_part(db: Session, payload: schemas.PartCreate, actor: User) -> Part:
    if _by_sku(db, payload.sku) is not None:
        raise Conflict("sku_taken", "Артикул уже используется")
    part = Part(
        name=payload.name,
        sku=payload.sku,
        category=payload.category,
        unit=payload.unit,
        purchase_price=payload.purchase_price,
        sale_price=payload.sale_price,
        min_quantity=payload.min_quantity,
        notes=payload.notes,
    )
    db.add(part)
    db.flush()
    audit.log(
        db,
        actor,
        "part.created",
        "part",
        part.id,
        f"Создана запчасть {part.sku}",
    )
    db.commit()
    db.refresh(part)
    return part


def get_part(db: Session, part_id: int) -> Part:
    part = db.get(Part, part_id)
    if part is None:
        raise NotFound("not_found", "Запчасть не найдена")
    return part


def update_part(
    db: Session, part_id: int, payload: schemas.PartUpdate, actor: User
) -> Part:
    part = get_part(db, part_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(part, key, value)
    part.updated_at = _now()
    audit.log(
        db,
        actor,
        "part.updated",
        "part",
        part.id,
        f"Обновлена запчасть {part.sku}",
    )
    db.commit()
    db.refresh(part)
    return part


def deactivate_part(db: Session, part_id: int, actor: User) -> Part:
    part = get_part(db, part_id)
    part.is_active = False
    part.updated_at = _now()
    audit.log(
        db,
        actor,
        "part.deactivated",
        "part",
        part.id,
        f"Запчасть {part.sku} снята с учёта",
    )
    db.commit()
    db.refresh(part)
    return part


def list_parts(
    db: Session,
    search: str | None,
    category: str | None,
    is_active: bool | None,
    page: int,
    page_size: int,
) -> tuple[list[Part], int]:
    filters = []
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(or_(Part.name.ilike(pattern), Part.sku.ilike(pattern)))
    if category:
        filters.append(Part.category == category)
    if is_active is not None:
        filters.append(Part.is_active.is_(is_active))
    total = db.scalar(select(func.count(Part.id)).where(*filters)) or 0
    rows = list(
        db.scalars(
            select(Part)
            .where(*filters)
            .order_by(Part.name, Part.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return rows, total


def role_view(part: Part, user: User) -> schemas.PartOut:
    data = schemas.PartOut.model_validate(part)
    if user.role.value == "master":
        data.purchase_price = None
    return data


def receive_stock(
    db: Session,
    payload: schemas.ReceiptCreate,
    actor: User,
) -> tuple[StockMovement, Part]:
    part = db.scalar(select(Part).where(Part.id == payload.part_id).with_for_update())
    if part is None:
        raise NotFound("not_found", "Запчасть не найдена")
    if not part.is_active:
        raise Conflict("invalid_part", "Запчасть снята с учёта")
    part.quantity_on_hand += payload.quantity
    part.updated_at = _now()
    movement = StockMovement(
        part_id=part.id,
        type=StockMovementType.receipt,
        quantity_delta=payload.quantity,
        unit_purchase_price=payload.unit_purchase_price,
        unit_sale_price=(
            payload.unit_sale_price
            if payload.unit_sale_price is not None
            else part.sale_price
        ),
        user_id=actor.id,
        comment=payload.comment,
    )
    db.add(movement)
    db.flush()
    audit.log(
        db,
        actor,
        "stock.receipt",
        "part",
        part.id,
        f"Поступление {part.sku}: +{payload.quantity}",
    )
    db.commit()
    db.refresh(movement)
    db.refresh(part)
    return movement, part


def movement_view(
    db: Session, movement: StockMovement, actor: User | None = None
) -> schemas.MovementOut:
    user = db.get(User, movement.user_id)
    purchase_price = movement.unit_purchase_price
    if actor is not None and actor.role == Role.master:
        purchase_price = None
    return schemas.MovementOut(
        id=movement.id,
        part_id=movement.part_id,
        type=movement.type.value,
        quantity_delta=movement.quantity_delta,
        unit_purchase_price=purchase_price,
        unit_sale_price=movement.unit_sale_price,
        order_id=movement.order_id,
        order_part_id=movement.order_part_id,
        user=schemas.UserRef(id=user.id, full_name=user.full_name),
        comment=movement.comment,
        created_at=movement.created_at,
    )


def list_movements(
    db: Session,
    user: User,
    part_id: int | None,
    order_id: int | None,
    type_: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[StockMovement], int]:
    filters = []
    if part_id is not None:
        filters.append(StockMovement.part_id == part_id)
    if order_id is not None:
        filters.append(StockMovement.order_id == order_id)
    if type_:
        filters.append(StockMovement.type == StockMovementType(type_))
    if date_from is not None:
        filters.append(StockMovement.created_at >= date_from)
    if date_to is not None:
        filters.append(StockMovement.created_at <= date_to)
    if user.role.value == "master":
        filters.append(
            StockMovement.order_id.in_(
                select(OrderAssignment.order_id).where(
                    OrderAssignment.master_id == user.id,
                    OrderAssignment.unassigned_at.is_(None),
                )
            )
        )
    total = db.scalar(select(func.count(StockMovement.id)).where(*filters)) or 0
    rows = list(
        db.scalars(
            select(StockMovement)
            .where(*filters)
            .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return rows, total
