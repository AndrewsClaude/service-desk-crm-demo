from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.db.enums import OrderStatus, Role
from app.db.models.user import User
from app.modules.orders import schemas, service

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=schemas.OrderListResponse)
def list_orders(
    q: str | None = None,
    status: OrderStatus | None = None,
    master_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.OrderListResponse:
    items, total = service.list_orders(
        db, user, q, status, master_id, date_from, date_to, sort, page, page_size
    )
    return schemas.OrderListResponse(
        items=[schemas.OrderListItem.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", status_code=201, response_model=None)
def create_order(
    payload: schemas.OrderCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> dict:
    order = service.create_order(db, payload, actor)
    return service.order_card(db, order, actor)


@router.get("/{order_id}", response_model=None)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    order = service.get_order_for(db, order_id, user)
    return service.order_card(db, order, user)


@router.patch("/{order_id}", response_model=None)
def update_order(
    order_id: int,
    payload: schemas.OrderUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> dict:
    order = service.get_order(db, order_id)
    service.update_order(db, order, payload, actor)
    return service.order_card(db, order, actor)


@router.post("/{order_id}/status", response_model=None)
def change_status(
    order_id: int,
    payload: schemas.StatusChange,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    order = service.get_order_for(db, order_id, user)
    service.transition_order(db, order, payload.status, user, payload.comment)
    return service.order_card(db, order, user)


@router.post("/{order_id}/assignments", response_model=None)
def assign_masters(
    order_id: int,
    payload: schemas.AssignmentsRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> dict:
    order = service.get_order(db, order_id)
    service.assign_masters(db, order, payload.master_ids, actor)
    return {"assignments": service.order_card(db, order, actor)["masters"]}


@router.delete("/{order_id}/assignments/{assignment_id}", response_model=None)
def unassign_master(
    order_id: int,
    assignment_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> dict:
    order = service.get_order(db, order_id)
    service.unassign_master(db, order, assignment_id, actor)
    return {"message": "Мастер снят с заявки"}


@router.post("/{order_id}/reopen", response_model=None)
def reopen_order(
    order_id: int,
    payload: schemas.ReopenRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> dict:
    order = service.get_order(db, order_id)
    service.reopen_order(db, order, payload.reason, actor)
    return service.order_card(db, order, actor)


@router.get("/{order_id}/history", response_model=schemas.HistoryResponse)
def order_history(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.HistoryResponse:
    order = service.get_order_for(db, order_id, user)
    return schemas.HistoryResponse(
        items=[schemas.HistoryItem.model_validate(item) for item in service.order_history(db, order)]
    )
