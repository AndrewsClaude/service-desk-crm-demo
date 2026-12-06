from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.core.security import hash_password
from app.db.enums import Role
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.auth import service as auth_service
from app.modules.users.schemas import ResetPasswordRequest, UserCreate, UserUpdate


def list_users(
    db: Session,
    role: Role | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[User], int]:
    stmt = select(User)
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = list(
        db.scalars(
            stmt.order_by(User.full_name).offset((page - 1) * page_size).limit(page_size)
        ).all()
    )
    return items, total


def list_masters(db: Session) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .where(User.role == Role.master, User.is_active.is_(True))
            .order_by(User.full_name)
        ).all()
    )


def _active_directors(db: Session, exclude_id: int | None = None) -> int:
    stmt = select(func.count()).select_from(User).where(
        User.role == Role.director, User.is_active.is_(True)
    )
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    return db.scalar(stmt) or 0


def _ensure_username_available(db: Session, username: str) -> None:
    if db.scalar(select(User.id).where(User.username == username)):
        raise Conflict("username_taken", "Этот логин уже занят")


def _ensure_email_available(db: Session, email: str | None, exclude_id: int | None = None) -> None:
    if email is None:
        return
    stmt = select(User.id).where(User.email == email)
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    if db.scalar(stmt):
        raise Conflict("email_taken", "Этот e-mail уже используется")


def _ensure_not_last_director(db: Session, user: User) -> None:
    if not user.is_active or user.role != Role.director:
        return
    if _active_directors(db, exclude_id=user.id) == 0:
        raise Conflict("last_director", "Нельзя оставить систему без активного руководителя")


def create_user(db: Session, payload: UserCreate, actor: User) -> User:
    email = payload.email or None
    _ensure_username_available(db, payload.username)
    _ensure_email_available(db, email)

    user = User(
        full_name=payload.full_name,
        username=payload.username,
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        specialization=payload.specialization,
    )
    db.add(user)
    db.flush()
    audit.log(
        db,
        actor,
        "user.created",
        "user",
        user.id,
        f"Создан сотрудник {user.full_name}",
        {"role": user.role.value},
    )
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, payload: UserUpdate, actor: User) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("user_not_found", "Сотрудник не найден")

    if payload.role is not None and payload.role != user.role:
        _ensure_not_last_director(db, user)
        old_role = user.role.value
        user.role = payload.role
        auth_service.revoke_user_sessions(db, user.id)
        audit.log(
            db,
            actor,
            "user.role_changed",
            "user",
            user.id,
            f"Роль сотрудника {user.full_name} изменена",
            {"old_role": old_role, "new_role": user.role.value},
        )

    if payload.is_active is not None and payload.is_active != user.is_active:
        if not payload.is_active:
            if user.id == actor.id:
                raise Conflict(
                    "cannot_deactivate_self", "Нельзя деактивировать собственную учётную запись"
                )
            _ensure_not_last_director(db, user)
            auth_service.revoke_user_sessions(db, user.id)
        user.is_active = payload.is_active
        audit.log(
            db,
            actor,
            "user.updated",
            "user",
            user.id,
            f"Статус учётной записи {user.full_name} изменён",
            {"is_active": user.is_active},
        )

    if payload.email is not None:
        email = payload.email or None
        _ensure_email_available(db, email, exclude_id=user.id)
        user.email = email

    for field in ("full_name", "specialization"):
        value = getattr(payload, field)
        if value is not None:
            setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return user


def deactivate_user(db: Session, user_id: int, actor: User) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("user_not_found", "Сотрудник не найден")
    if not user.is_active:
        return user
    if user.id == actor.id:
        raise Conflict("cannot_deactivate_self", "Нельзя деактивировать собственную учётную запись")
    _ensure_not_last_director(db, user)

    user.is_active = False
    auth_service.revoke_user_sessions(db, user.id)
    audit.log(
        db,
        actor,
        "user.deactivated",
        "user",
        user.id,
        f"Учётная запись {user.full_name} деактивирована",
    )
    db.commit()
    db.refresh(user)
    return user


def reset_password(db: Session, user_id: int, payload: ResetPasswordRequest, actor: User) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("user_not_found", "Сотрудник не найден")

    user.password_hash = hash_password(payload.new_password)
    auth_service.revoke_user_sessions(db, user.id)
    audit.log(
        db,
        actor,
        "user.password_reset",
        "user",
        user.id,
        f"Пароль сотрудника {user.full_name} сброшен",
    )
    db.commit()
    db.refresh(user)
    return user
