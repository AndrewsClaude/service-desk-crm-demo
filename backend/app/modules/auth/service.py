from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequest
from app.core.security import hash_password, hash_token, new_session_token, verify_password
from app.db.models.session import Session as SessionModel
from app.db.models.user import User
from app.modules.audit import service as audit

# Хеш-заглушка выравнивает время ответа для несуществующего логина.
_TIMING_HASH = hash_password("timing-equalizer-not-a-password")


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        verify_password(password, _TIMING_HASH)
        return None
    if not verify_password(password, user.password_hash) or not user.is_active:
        return None
    return user


def create_session(db: Session, user: User, ttl_hours: int | None = None) -> tuple[str, SessionModel]:
    ttl = ttl_hours if ttl_hours is not None else get_settings().session_ttl_hours
    token = new_session_token()
    session = SessionModel(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=datetime.now(UTC) + timedelta(hours=ttl),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return token, session


def get_session(db: Session, token: str) -> SessionModel | None:
    return db.scalar(select(SessionModel).where(SessionModel.token_hash == hash_token(token)))


def get_session_user(db: Session, token: str) -> User | None:
    now = datetime.now(UTC)
    session = get_session(db, token)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        return None
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        return None
    if session.last_seen_at is None or (now - session.last_seen_at) > timedelta(minutes=5):
        session.last_seen_at = now
        db.commit()
    return user


def revoke_session(db: Session, token: str) -> None:
    db.execute(
        update(SessionModel)
        .where(SessionModel.token_hash == hash_token(token), SessionModel.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()


def revoke_user_sessions(db: Session, user_id: int, keep_session_id: int | None = None) -> None:
    stmt = (
        update(SessionModel)
        .where(SessionModel.user_id == user_id, SessionModel.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    if keep_session_id is not None:
        stmt = stmt.where(SessionModel.id != keep_session_id)
    db.execute(stmt)


def change_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str,
    current_token: str | None,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise BadRequest("invalid_current_password", "Текущий пароль указан неверно")

    user.password_hash = hash_password(new_password)
    current_session = get_session(db, current_token) if current_token else None
    revoke_user_sessions(
        db, user.id, keep_session_id=current_session.id if current_session else None
    )
    audit.log(db, user, "user.password_changed", "user", user.id, "Пароль изменён")
    db.commit()
