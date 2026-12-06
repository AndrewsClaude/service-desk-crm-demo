from datetime import datetime

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core import idempotency
from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import BadRequest
from app.db.enums import Role, StockMovementType
from app.db.models.user import User
from app.modules.inventory import schemas, service

stock_router = APIRouter(tags=["inventory"])

ENDPOINT = "POST /stock/receipts"


@stock_router.post(
    "/stock/receipts",
    response_model=schemas.ReceiptOut,
    status_code=201,
    response_model_exclude_none=True,
)
def create_receipt(
    payload: schemas.ReceiptCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
):
    body = payload.model_dump(mode="json")
    existing = idempotency.begin(db, actor, ENDPOINT, idempotency_key, body)
    if existing is not None:
        return JSONResponse(
            content=existing.response_body,
            status_code=200 if existing.response_status == 201 else existing.response_status,
        )

    movement, part = service.receive_stock(db, payload, actor)
    view = schemas.ReceiptOut(
        movement=service.movement_view(db, movement),
        part=service.role_view(part, actor),
    )
    response_body = view.model_dump(mode="json")
    idempotency.save(
        db,
        actor,
        ENDPOINT,
        idempotency_key or "",
        body,
        201,
        response_body,
    )
    db.commit()
    return view


@stock_router.get(
    "/stock/movements",
    response_model=schemas.MovementListResponse,
    response_model_exclude_none=True,
)
def list_movements(
    part_id: int | None = None,
    order_id: int | None = None,
    type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> schemas.MovementListResponse:
    if type is not None:
        try:
            StockMovementType(type)
        except ValueError as exc:
            raise BadRequest(
                "validation_failed", "Неизвестный тип движения"
            ) from exc
    rows, total = service.list_movements(
        db, user, part_id, order_id, type, date_from, date_to, page, page_size
    )
    return schemas.MovementListResponse(
        items=[service.movement_view(db, row, user) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
