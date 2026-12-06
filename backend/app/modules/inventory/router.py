from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.inventory import schemas, service

router = APIRouter(prefix="/parts", tags=["inventory"])


@router.get("", response_model=schemas.PartListResponse, response_model_exclude_none=True)
def list_parts(
    search: str | None = None,
    q: str | None = None,
    category: str | None = None,
    is_active: bool | None = None,
    active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> schemas.PartListResponse:
    rows, total = service.list_parts(
        db, search or q, category, active if active is not None else is_active, page, page_size
    )
    return schemas.PartListResponse(
        items=[service.role_view(part, user) for part in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{part_id}", response_model=schemas.PartOut, response_model_exclude_none=True)
def get_part(
    part_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> schemas.PartOut:
    return service.role_view(service.get_part(db, part_id), user)


@router.post("", response_model=schemas.PartOut, status_code=201, response_model_exclude_none=True)
def create_part(
    payload: schemas.PartCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
) -> schemas.PartOut:
    return schemas.PartOut.model_validate(service.create_part(db, payload, actor))


@router.patch("/{part_id}", response_model=schemas.PartOut, response_model_exclude_none=True)
def update_part(
    part_id: int,
    payload: schemas.PartUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
) -> schemas.PartOut:
    return schemas.PartOut.model_validate(
        service.update_part(db, part_id, payload, actor)
    )


@router.post("/{part_id}/deactivate", response_model=schemas.PartOut, response_model_exclude_none=True)
def deactivate_part(
    part_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
) -> schemas.PartOut:
    return schemas.PartOut.model_validate(service.deactivate_part(db, part_id, actor))
