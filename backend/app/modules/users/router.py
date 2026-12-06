from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.auth.schemas import MessageResponse, UserOut
from app.modules.users import service
from app.modules.users.schemas import (
    ResetPasswordRequest,
    UserCreate,
    UserListResponse,
    UserOptionListResponse,
    UserOptionOut,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=UserListResponse | UserOptionListResponse)
def list_users(
    role: Role | None = None,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != Role.director:
        masters = service.list_masters(db)
        return UserOptionListResponse(
            items=[UserOptionOut.model_validate(master) for master in masters],
            total=len(masters),
            page=1,
            page_size=len(masters),
        )

    items, total = service.list_users(db, role, is_active, page, page_size)
    return UserListResponse(
        items=[UserOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
) -> UserOut:
    return UserOut.model_validate(service.create_user(db, payload, actor))


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
) -> UserOut:
    return UserOut.model_validate(service.update_user(db, user_id, payload, actor))


@router.post("/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
) -> UserOut:
    return UserOut.model_validate(service.deactivate_user(db, user_id, actor))


@router.post("/{user_id}/reset-password", response_model=MessageResponse)
def reset_password(
    user_id: int,
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director)),
) -> MessageResponse:
    service.reset_password(db, user_id, payload, actor)
    return MessageResponse(message="Пароль сброшен")
