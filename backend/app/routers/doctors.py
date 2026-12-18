from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ROLE_ADMIN, ROLE_MEDWORKER, get_current_user, require_roles
from app.models import Cabinet, Doctor, Specialty, User
from app.schemas import DoctorBrief, DoctorPayload, Message
from app.services.common import (
    DOCTOR_LOAD_OPTIONS,
    commit_or_conflict,
    delete_or_conflict,
    get_doctor_loaded,
    get_or_404,
    get_user_loaded,
)

router = APIRouter(prefix="/api", tags=["Врачи"])
admin_router = APIRouter(prefix="/api/admin/doctors", tags=["Администрирование: врачи"])

admin_only = require_roles(ROLE_ADMIN)


def _validate_doctor_links(
    db: Session,
    user_id: int,
    specialty_id: int,
    cabinet_id: int,
    exclude_doctor_id: int | None = None,
) -> None:
    user = get_user_loaded(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=422,
            detail="Указанный пользователь не найден",
        )
    if user.role.role_name != ROLE_MEDWORKER:
        raise HTTPException(
            status_code=422,
            detail="Профиль врача можно создать только пользователю с ролью «медработник»",
        )
    existing_query = select(Doctor.id).where(Doctor.user_id == user_id)
    if exclude_doctor_id is not None:
        existing_query = existing_query.where(Doctor.id != exclude_doctor_id)
    if db.scalar(existing_query) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Для этого пользователя уже создан профиль врача",
        )
    if db.get(Specialty, specialty_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Указанная специальность не найдена",
        )
    if db.get(Cabinet, cabinet_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Указанный кабинет не найден",
        )


@router.get("/doctors", response_model=list[DoctorBrief])
def list_doctors(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Doctor]:
    return list(
        db.scalars(select(Doctor).options(*DOCTOR_LOAD_OPTIONS).order_by(Doctor.id))
    )


@admin_router.get("", response_model=list[DoctorBrief])
def admin_list_doctors(
    _: User = Depends(admin_only), db: Session = Depends(get_db)
) -> list[Doctor]:
    return list(
        db.scalars(select(Doctor).options(*DOCTOR_LOAD_OPTIONS).order_by(Doctor.id))
    )


@admin_router.post("", response_model=DoctorBrief, status_code=201)
def create_doctor(
    payload: DoctorPayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Doctor:
    _validate_doctor_links(
        db, payload.user_id, payload.specialty_id, payload.cabinet_id
    )
    obj = Doctor(
        user_id=payload.user_id,
        specialty_id=payload.specialty_id,
        cabinet_id=payload.cabinet_id,
    )
    db.add(obj)
    commit_or_conflict(db, "Не удалось создать профиль врача")
    return get_doctor_loaded(db, obj.id)


@admin_router.put("/{doctor_id}", response_model=DoctorBrief)
def update_doctor(
    doctor_id: int,
    payload: DoctorPayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Doctor:
    obj = get_or_404(db, Doctor, doctor_id, "Профиль врача")
    _validate_doctor_links(
        db,
        payload.user_id,
        payload.specialty_id,
        payload.cabinet_id,
        exclude_doctor_id=doctor_id,
    )
    obj.user_id = payload.user_id
    obj.specialty_id = payload.specialty_id
    obj.cabinet_id = payload.cabinet_id
    commit_or_conflict(db, "Не удалось сохранить профиль врача")
    return get_doctor_loaded(db, obj.id)


@admin_router.delete("/{doctor_id}", response_model=Message)
def delete_doctor(
    doctor_id: int,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Message:
    obj = get_or_404(db, Doctor, doctor_id, "Профиль врача")
    delete_or_conflict(
        db,
        obj,
        "Невозможно удалить профиль врача: есть связанные осмотры или назначения",
    )
    return Message(message="Профиль врача удалён")
