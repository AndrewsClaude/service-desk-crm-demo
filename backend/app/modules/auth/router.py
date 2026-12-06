from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import COOKIE_NAME, get_current_user
from app.core.errors import Unauthorized
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.auth import service as auth_service
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> LoginResponse:
    user = auth_service.authenticate(db, payload.username, payload.password)
    if user is None:
        raise Unauthorized("invalid_credentials", "Неверный логин или пароль")

    token, _ = auth_service.create_session(db, user)
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        path="/",
        secure=settings.frontend_origin.startswith("https://"),
    )
    audit.log(db, user, "auth.login", "user", user.id, f"Вход в систему: {user.username}")
    db.commit()
    return LoginResponse(user=UserOut.model_validate(user))


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        auth_service.revoke_session(db, token)
    response.delete_cookie(COOKIE_NAME, path="/")
    response.status_code = 204
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MessageResponse:
    auth_service.change_password(
        db,
        user,
        payload.current_password,
        payload.new_password,
        request.state.session_token,
    )
    return MessageResponse(message="Пароль изменён")
