from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.security import read_session_token

ROLE_ADMIN = "администратор"
ROLE_REGISTRAR = "регистратор"
ROLE_MEDWORKER = "медработник"

settings = get_settings()


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = request.cookies.get(settings.cookie_name)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется аутентификация",
        )
    user_id = read_session_token(token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия недействительна или истекла",
        )
    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.doctor))
        .where(User.id == user_id)
    )
    if user is None or user.is_blocked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь не найден или заблокирован",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.role_name
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Недостаточно прав для выполнения операции",
            )
        return current_user

    return dependency


def get_doctor_user(current_user: User = Depends(require_roles(ROLE_MEDWORKER))) -> User:
    if current_user.doctor is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Профиль врача не создан. Обратитесь к администратору.",
        )
    return current_user


def get_clinical_user(
    current_user: User = Depends(require_roles(ROLE_REGISTRAR, ROLE_MEDWORKER)),
) -> User:
    if current_user.role.role_name == ROLE_MEDWORKER and current_user.doctor is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Профиль врача не создан. Обратитесь к администратору.",
        )
    return current_user
