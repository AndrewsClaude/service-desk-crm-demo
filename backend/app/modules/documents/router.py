from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.documents import service

router = APIRouter(tags=["documents"])

HTML = "text/html; charset=utf-8"


@router.get("/orders/{order_id}/documents/receipt")
def receipt(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> Response:
    return Response(
        content=service.render_receipt(db, order_id, actor),
        media_type=HTML,
    )


@router.get("/orders/{order_id}/documents/act")
def act(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> Response:
    return Response(
        content=service.render_act(db, order_id, actor),
        media_type=HTML,
    )
