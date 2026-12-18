from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Assignment,
    Doctor,
    Exam,
    MedicalService,
    User,
)


def get_or_404[ModelT](db: Session, model: type[ModelT], object_id: int, label: str) -> ModelT:
    obj = db.get(model, object_id)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{label} не найден(а)",
        )
    return obj


def lookup_id_by_name(db: Session, model: Any, name: str, label: str) -> int:
    obj = db.scalar(select(model).where(model.name == name))
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Справочник «{label}» не инициализирован: отсутствует значение «{name}»",
        )
    return obj.id


def commit_or_conflict(db: Session, message: str) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message) from None


def delete_or_conflict(db: Session, obj: Any, message: str) -> None:
    try:
        db.delete(obj)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message) from None


USER_LOAD_OPTIONS = (joinedload(User.role), joinedload(User.doctor))
DOCTOR_LOAD_OPTIONS = (
    joinedload(Doctor.user),
    joinedload(Doctor.specialty),
    joinedload(Doctor.cabinet),
)
SERVICE_LOAD_OPTIONS = (joinedload(MedicalService.service_type),)
EXAM_LOAD_OPTIONS = (
    joinedload(Exam.patient),
    joinedload(Exam.exam_type),
    joinedload(Exam.exam_status),
    joinedload(Exam.doctor).joinedload(Doctor.user),
    joinedload(Exam.doctor).joinedload(Doctor.specialty),
    joinedload(Exam.doctor).joinedload(Doctor.cabinet),
)
ASSIGNMENT_LOAD_OPTIONS = (
    joinedload(Assignment.patient),
    joinedload(Assignment.assignment_status),
    joinedload(Assignment.service).joinedload(MedicalService.service_type),
    joinedload(Assignment.doctor).joinedload(Doctor.user),
    joinedload(Assignment.doctor).joinedload(Doctor.specialty),
    joinedload(Assignment.doctor).joinedload(Doctor.cabinet),
)


def get_user_loaded(db: Session, user_id: int) -> User | None:
    return db.scalar(
        select(User).options(*USER_LOAD_OPTIONS).where(User.id == user_id)
    )


def get_doctor_loaded(db: Session, doctor_id: int) -> Doctor | None:
    return db.scalar(
        select(Doctor).options(*DOCTOR_LOAD_OPTIONS).where(Doctor.id == doctor_id)
    )


def get_service_loaded(db: Session, service_id: int) -> MedicalService | None:
    return db.scalar(
        select(MedicalService)
        .options(*SERVICE_LOAD_OPTIONS)
        .where(MedicalService.id == service_id)
    )


def get_exam_loaded(db: Session, exam_id: int, *, lock: bool = False) -> Exam | None:
    if lock:
        db.execute(select(Exam.id).where(Exam.id == exam_id).with_for_update())
    return db.scalar(
        select(Exam)
        .options(*EXAM_LOAD_OPTIONS)
        .where(Exam.id == exam_id)
        .execution_options(populate_existing=True)
    )


def get_assignment_loaded(
    db: Session, assignment_id: int, *, lock: bool = False
) -> Assignment | None:
    if lock:
        db.execute(select(Assignment.id).where(Assignment.id == assignment_id).with_for_update())
    return db.scalar(
        select(Assignment)
        .options(*ASSIGNMENT_LOAD_OPTIONS)
        .where(Assignment.id == assignment_id)
        .execution_options(populate_existing=True)
    )
