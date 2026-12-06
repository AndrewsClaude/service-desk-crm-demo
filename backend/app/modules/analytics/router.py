from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.analytics import schemas, service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=schemas.SummaryOut, response_model_exclude_none=True)
def summary(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.SummaryOut:
    return service.summary(db, date_from, date_to, user)


@router.get("/orders-by-status", response_model=schemas.StatusListOut)
def orders_by_status(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.StatusListOut:
    return service.orders_by_status(db, date_from, date_to, user)


@router.get("/master-load", response_model=schemas.MasterLoadOut)
def master_load(
    period: date | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.MasterLoadOut:
    return schemas.MasterLoadOut(
        items=[
            schemas.MasterLoadRow(**row)
            for row in service.master_load(db, period, user, date_from, date_to)
        ]
    )


@router.get("/revenue", response_model=schemas.RevenueOut)
def revenue(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.RevenueOut:
    return schemas.RevenueOut(
        **service.revenue_view(db, date_from, date_to, user)
    )
