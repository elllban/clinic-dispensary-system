from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ROLE_ADMIN, ROLE_MEDWORKER, require_roles
from app.models import Role, User
from app.schemas import Page, UserCreate, UserOut, UserUpdate
from app.security import hash_password
from app.services.common import (
    USER_LOAD_OPTIONS,
    commit_or_conflict,
    get_or_404,
    get_user_loaded,
)

router = APIRouter(prefix="/api/admin/users", tags=["Администрирование: пользователи"])

admin_only = require_roles(ROLE_ADMIN)


def _get_role(db: Session, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(
            status_code=422,
            detail="Указанная роль не найдена",
        )
    return role


def _ensure_unique_login(
    db: Session, login: str, exclude_user_id: int | None = None
) -> None:
    query = select(User.id).where(User.login == login)
    if exclude_user_id is not None:
        query = query.where(User.id != exclude_user_id)
    if db.scalar(query) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        )


@router.get("", response_model=Page[UserOut])
def list_users(
    q: str | None = Query(default=None, max_length=100),
    role_id: int | None = Query(default=None, gt=0),
    is_blocked: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Page[UserOut]:
    conditions = []
    if q:
        pattern = f"%{q}%"
        conditions.append(
            or_(
                User.surname.ilike(pattern),
                User.first_name.ilike(pattern),
                User.patronymic.ilike(pattern),
                User.login.ilike(pattern),
            )
        )
    if role_id is not None:
        conditions.append(User.role_id == role_id)
    if is_blocked is not None:
        conditions.append(User.is_blocked == is_blocked)

    total = db.scalar(select(func.count()).select_from(User).where(*conditions)) or 0
    items = list(
        db.scalars(
            select(User)
            .options(*USER_LOAD_OPTIONS)
            .where(*conditions)
            .order_by(User.surname, User.first_name, User.id)
            .limit(limit)
            .offset(offset)
        )
    )
    return Page[UserOut](items=items, total=total)


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: int,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> User:
    user = get_user_loaded(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")
    return user


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> User:
    _get_role(db, payload.role_id)
    _ensure_unique_login(db, payload.login)
    obj = User(
        role_id=payload.role_id,
        surname=payload.surname,
        first_name=payload.first_name,
        patronymic=payload.patronymic,
        login=payload.login,
        password_hash=hash_password(payload.password),
        is_blocked=payload.is_blocked,
    )
    db.add(obj)
    commit_or_conflict(db, "Не удалось создать пользователя")
    return get_user_loaded(db, obj.id)


@router.put("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    current_user: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> User:
    user = get_or_404(db, User, user_id, "Пользователь")
    role = _get_role(db, payload.role_id)
    _ensure_unique_login(db, payload.login, exclude_user_id=user_id)

    if user.id == current_user.id:
        if payload.is_blocked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Нельзя заблокировать собственную учётную запись",
            )
        if payload.role_id != user.role_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Нельзя изменить роль собственной учётной записи",
            )

    loaded_user = get_user_loaded(db, user.id)
    if (
        loaded_user is not None
        and loaded_user.doctor is not None
        and role.role_name != ROLE_MEDWORKER
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя сменить роль пользователю с профилем врача на роль, отличную от «медработник»",
        )

    user.role_id = payload.role_id
    user.surname = payload.surname
    user.first_name = payload.first_name
    user.patronymic = payload.patronymic
    user.login = payload.login
    user.is_blocked = payload.is_blocked
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    commit_or_conflict(db, "Не удалось сохранить пользователя")
    return get_user_loaded(db, user.id)
