from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.orders import service as orders_service
from app.modules.orders.diagnostics import schemas, service

router = APIRouter(prefix="/orders", tags=["diagnostics"])


def _payload(db: Session, diagnostic) -> schemas.DiagnosticOut:
    author = db.get(User, diagnostic.author_id)
    return schemas.DiagnosticOut(
        id=diagnostic.id,
        order_id=diagnostic.order_id,
        author=schemas.AuthorRef(id=author.id, full_name=author.full_name),
        description=diagnostic.description,
        findings=diagnostic.findings,
        proposed_works=diagnostic.proposed_works,
        needed_parts=diagnostic.needed_parts,
        estimated_cost=diagnostic.estimated_cost,
        created_at=diagnostic.created_at,
    )


@router.get("/{order_id}/diagnostics", response_model=schemas.DiagnosticListResponse)
def list_diagnostics(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.DiagnosticListResponse:
    order = orders_service.get_order_for(db, order_id, user)
    items = service.list_diagnostics(db, order, user)
    return schemas.DiagnosticListResponse(
        items=[_payload(db, diagnostic) for diagnostic in items]
    )


@router.post(
    "/{order_id}/diagnostics",
    response_model=schemas.DiagnosticOut,
    status_code=201,
)
def add_diagnostic(
    order_id: int,
    payload: schemas.DiagnosticCreate,
    db: Session = Depends(get_db),
    author: User = Depends(require_roles(Role.director, Role.master)),
) -> schemas.DiagnosticOut:
    order = orders_service.get_order_for(db, order_id, author)
    diagnostic = service.add_diagnostic(db, order, author, payload)
    return _payload(db, diagnostic)
