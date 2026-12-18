from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import LoginRequest, Message, UserOut
from app.security import (
    clear_session_cookie,
    create_session_token,
    hash_password,
    password_needs_rehash,
    set_session_cookie,
    verify_password,
)
from app.services.common import USER_LOAD_OPTIONS, commit_or_conflict

router = APIRouter(prefix="/api/auth", tags=["Аутентификация"])


@router.post("/login", response_model=UserOut, summary="Вход в систему")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> User:
    user = db.scalar(
        select(User).options(*USER_LOAD_OPTIONS).where(User.login == payload.login)
    )
    if (
        user is None
        or not verify_password(payload.password, user.password_hash)
        or user.is_blocked
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль, либо учётная запись заблокирована",
        )
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        commit_or_conflict(db, "Не удалось обновить данные пользователя")
    set_session_cookie(response, create_session_token(user.id))
    return user


@router.post("/logout", response_model=Message, summary="Выход из системы")
def logout(response: Response) -> Message:
    clear_session_cookie(response)
    return Message(message="Вы вышли из системы")


@router.get("/me", response_model=UserOut, summary="Текущий пользователь")
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user
