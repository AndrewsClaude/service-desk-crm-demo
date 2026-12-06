from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import BadRequest, Forbidden, NotFound, Unauthorized
from app.db.enums import Role
from app.db.models.order import RepairOrder
from app.db.models.user import User
from app.modules.auth import service as auth_service

COOKIE_NAME = "sd_session"


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise Unauthorized("unauthorized", "Требуется вход в систему")
    user = auth_service.get_session_user(db, token)
    if user is None:
        raise Unauthorized("unauthorized", "Сессия истекла, войдите снова")
    request.state.session_token = token
    return user


def require_roles(*roles: Role):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise Forbidden("forbidden", "Недостаточно прав")
        return user

    return dependency


def assert_order_access(order: RepairOrder, user: User) -> None:
    if user.role != Role.master:
        return
    assigned = any(
        assignment.master_id == user.id and assignment.unassigned_at is None
        for assignment in order.assignments
    )
    if not assigned:
        raise NotFound("not_found", "Заявка не найдена")


def ensure_master_role(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or not user.is_active or user.role != Role.master:
        raise BadRequest("invalid_master", "Выбранный сотрудник не является активным мастером")
    return user
