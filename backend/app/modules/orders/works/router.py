from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.db.models.user import User
from app.modules.orders import service as orders_service
from app.modules.orders.works import schemas, service

router = APIRouter(tags=["works"])


def _payload(work, executor: User) -> schemas.WorkOut:
    return schemas.WorkOut(
        id=work.id,
        order_id=work.order_id,
        title=work.title,
        description=work.description,
        executor=schemas.ExecutorRef(id=executor.id, full_name=executor.full_name),
        performed_at=work.performed_at,
        cost=work.cost,
        comment=work.comment,
        created_at=work.created_at,
    )


@router.get("/orders/{order_id}/works", response_model=schemas.WorkListResponse)
def list_works(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.WorkListResponse:
    order = orders_service.get_order_for(db, order_id, user)
    rows = service.list_works(db, order, user)
    return schemas.WorkListResponse(
        items=[_payload(work, executor) for work, executor in rows]
    )


@router.post(
    "/orders/{order_id}/works", response_model=schemas.WorkOut, status_code=201
)
def add_work(
    order_id: int,
    payload: schemas.WorkCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> schemas.WorkOut:
    order = orders_service.get_order_for(db, order_id, actor)
    work, executor = service.add_work(db, order, actor, payload)
    return _payload(work, executor)


@router.patch("/works/{work_id}", response_model=schemas.WorkOut)
def update_work(
    work_id: int,
    payload: schemas.WorkUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
) -> schemas.WorkOut:
    work, executor = service.update_work(db, work_id, payload, actor)
    return _payload(work, executor)
