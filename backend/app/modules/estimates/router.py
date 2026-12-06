from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.estimates import schemas, service

router = APIRouter(tags=["estimates"])


@router.get("/orders/{order_id}/estimates", response_model=schemas.EstimateListResponse)
def list_estimates(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> schemas.EstimateListResponse:
    rows = service.list_estimates(db, order_id, actor)
    return schemas.EstimateListResponse(
        items=[service.view(db, row) for row in rows],
        total=len(rows),
    )


@router.post(
    "/orders/{order_id}/estimates",
    response_model=schemas.EstimateOut,
    status_code=201,
)
def create_estimate(
    order_id: int,
    payload: schemas.EstimateCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> schemas.EstimateOut:
    return service.view(
        db, service.propose_estimate(db, order_id, actor, payload.comment)
    )


@router.post("/estimates/{estimate_id}/approve", response_model=schemas.EstimateOut)
def approve_estimate(
    estimate_id: int,
    payload: schemas.EstimateDecision,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.EstimateOut:
    return service.view(
        db, service.approve_estimate(db, estimate_id, actor, payload.comment)
    )


@router.post("/estimates/{estimate_id}/reject", response_model=schemas.EstimateOut)
def reject_estimate(
    estimate_id: int,
    payload: schemas.EstimateReject,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.EstimateOut:
    return service.view(
        db, service.reject_estimate(db, estimate_id, actor, payload.comment)
    )
