from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core import idempotency
from app.core.db import get_db
from app.core.deps import require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.finance import schemas, service

router = APIRouter(tags=["finance"])

PAYMENT_ENDPOINT = "POST /orders/{id}/payments"
REFUND_ENDPOINT = "POST /payments/{id}/refunds"


@router.get("/orders/{order_id}/finance", response_model=schemas.FinanceOut)
def get_finance(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.FinanceOut:
    return service.finance(db, order_id, actor)


@router.post(
    "/orders/{order_id}/payments",
    response_model=schemas.PaymentOut,
    status_code=201,
)
def create_payment(
    order_id: int,
    payload: schemas.PaymentCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
):
    body = payload.model_dump(mode="json")
    existing = idempotency.begin(db, actor, PAYMENT_ENDPOINT, idempotency_key, body)
    if existing is not None:
        return JSONResponse(
            content=existing.response_body,
            status_code=200 if existing.response_status == 201 else existing.response_status,
        )
    payment = service.add_payment(db, order_id, payload, actor)
    view = service.payment_view(db, payment)
    response_body = view.model_dump(mode="json")
    idempotency.save(
        db,
        actor,
        PAYMENT_ENDPOINT,
        idempotency_key or "",
        body,
        201,
        response_body,
    )
    db.commit()
    return view


@router.get("/orders/{order_id}/payments", response_model=schemas.PaymentListResponse)
def list_payments(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.PaymentListResponse:
    rows, total = service.list_payments(db, order_id, actor)
    return schemas.PaymentListResponse(
        items=[service.payment_view(db, row) for row in rows],
        total=total,
    )


@router.post(
    "/payments/{payment_id}/refunds",
    response_model=schemas.RefundOut,
    status_code=201,
)
def create_refund(
    payment_id: int,
    payload: schemas.RefundCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
):
    body = payload.model_dump(mode="json")
    existing = idempotency.begin(db, actor, REFUND_ENDPOINT, idempotency_key, body)
    if existing is not None:
        return JSONResponse(
            content=existing.response_body,
            status_code=200 if existing.response_status == 201 else existing.response_status,
        )
    refund = service.add_refund(db, payment_id, payload, actor)
    view = service.refund_view(db, refund)
    response_body = view.model_dump(mode="json")
    idempotency.save(
        db,
        actor,
        REFUND_ENDPOINT,
        idempotency_key or "",
        body,
        201,
        response_body,
    )
    db.commit()
    return view


@router.get("/orders/{order_id}/refunds", response_model=schemas.RefundListResponse)
def list_refunds(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.RefundListResponse:
    rows, total = service.list_refunds(db, order_id, actor)
    return schemas.RefundListResponse(
        items=[service.refund_view(db, row) for row in rows],
        total=total,
    )
