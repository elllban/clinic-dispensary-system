from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants import (
    EXAM_STATUS_COMPLETED,
    EXAM_STATUS_NO_SHOW,
    EXAM_STATUS_PLANNED,
)
from app.database import get_db
from app.deps import (
    ROLE_MEDWORKER,
    ROLE_REGISTRAR,
    get_clinical_user,
    get_doctor_user,
    require_roles,
)
from app.models import Doctor, Exam, ExamStatus, ExamType, Patient, User
from app.schemas import ExamComplete, ExamCreate, ExamOut, ExamUpdate, Page
from app.services.common import (
    EXAM_LOAD_OPTIONS,
    commit_or_conflict,
    get_exam_loaded,
    get_or_404,
    lookup_id_by_name,
)

router = APIRouter(prefix="/api/exams", tags=["Осмотры"])

registrar_only = require_roles(ROLE_REGISTRAR)


def _ensure_exam_access(user: User, exam: Exam) -> None:
    if user.role.role_name == ROLE_REGISTRAR:
        return
    if user.doctor is None or exam.doctor_id != user.doctor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Медработник может просматривать только собственные осмотры",
        )


def _validate_exam_links(db: Session, doctor_id: int, exam_type_id: int) -> None:
    if db.get(Doctor, doctor_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Указанный врач не найден",
        )
    if db.get(ExamType, exam_type_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Указанный вид осмотра не найден",
        )


@router.get("", response_model=Page[ExamOut])
def list_exams(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    patient_id: int | None = Query(default=None, gt=0),
    doctor_id: int | None = Query(default=None, gt=0),
    exam_type_id: int | None = Query(default=None, gt=0),
    exam_status_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Page[ExamOut]:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail="Начало периода не может быть позже окончания",
        )

    effective_doctor_id = doctor_id
    if current_user.role.role_name == ROLE_MEDWORKER:
        effective_doctor_id = current_user.doctor.id

    conditions = []
    if date_from:
        conditions.append(Exam.planned_date >= date_from)
    if date_to:
        conditions.append(Exam.planned_date <= date_to)
    if patient_id:
        conditions.append(Exam.patient_id == patient_id)
    if effective_doctor_id:
        conditions.append(Exam.doctor_id == effective_doctor_id)
    if exam_type_id:
        conditions.append(Exam.exam_type_id == exam_type_id)
    if exam_status_id:
        conditions.append(Exam.exam_status_id == exam_status_id)

    total = db.scalar(select(func.count()).select_from(Exam).where(*conditions)) or 0
    items = list(
        db.scalars(
            select(Exam)
            .options(*EXAM_LOAD_OPTIONS)
            .where(*conditions)
            .order_by(Exam.planned_date, Exam.id)
            .limit(limit)
            .offset(offset)
        )
    )
    return Page[ExamOut](items=items, total=total)


@router.post("", response_model=ExamOut, status_code=201)
def create_exam(
    payload: ExamCreate,
    _: User = Depends(registrar_only),
    db: Session = Depends(get_db),
) -> Exam:
    get_or_404(db, Patient, payload.patient_id, "Пациент")
    _validate_exam_links(db, payload.doctor_id, payload.exam_type_id)
    planned_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_PLANNED, "Статус осмотра"
    )
    exam = Exam(
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        exam_type_id=payload.exam_type_id,
        exam_status_id=planned_status_id,
        planned_date=payload.planned_date,
    )
    db.add(exam)
    commit_or_conflict(db, "Не удалось создать осмотр")
    return get_exam_loaded(db, exam.id)


@router.get("/{exam_id}", response_model=ExamOut)
def get_exam(
    exam_id: int,
    current_user: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Exam:
    exam = get_exam_loaded(db, exam_id)
    if exam is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Осмотр не найден")
    _ensure_exam_access(current_user, exam)
    return exam


@router.put("/{exam_id}", response_model=ExamOut)
def update_planned_exam(
    exam_id: int,
    payload: ExamUpdate,
    _: User = Depends(registrar_only),
    db: Session = Depends(get_db),
) -> Exam:
    exam = get_exam_loaded(db, exam_id, lock=True)
    if exam is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Осмотр не найден")
    planned_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_PLANNED, "Статус осмотра"
    )
    if exam.exam_status_id != planned_status_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Изменять можно только запланированный осмотр",
        )
    _validate_exam_links(db, payload.doctor_id, payload.exam_type_id)
    exam.doctor_id = payload.doctor_id
    exam.exam_type_id = payload.exam_type_id
    exam.planned_date = payload.planned_date
    commit_or_conflict(db, "Не удалось сохранить осмотр")
    return get_exam_loaded(db, exam.id)


@router.post("/{exam_id}/no-show", response_model=ExamOut)
def mark_no_show(
    exam_id: int,
    _: User = Depends(registrar_only),
    db: Session = Depends(get_db),
) -> Exam:
    exam = get_exam_loaded(db, exam_id, lock=True)
    if exam is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Осмотр не найден")
    planned_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_PLANNED, "Статус осмотра"
    )
    no_show_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_NO_SHOW, "Статус осмотра"
    )
    if exam.exam_status_id != planned_status_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Отметить неявку можно только для запланированного осмотра",
        )
    exam.exam_status_id = no_show_status_id
    commit_or_conflict(db, "Не удалось отметить неявку")
    return get_exam_loaded(db, exam.id)


@router.post("/{exam_id}/complete", response_model=ExamOut)
def complete_exam(
    exam_id: int,
    payload: ExamComplete,
    current_user: User = Depends(get_doctor_user),
    db: Session = Depends(get_db),
) -> Exam:
    exam = get_exam_loaded(db, exam_id, lock=True)
    if exam is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Осмотр не найден")
    if exam.doctor_id != current_user.doctor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Закрывать можно только собственные осмотры",
        )
    planned_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_PLANNED, "Статус осмотра"
    )
    completed_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_COMPLETED, "Статус осмотра"
    )
    if exam.exam_status_id != planned_status_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Закрыть можно только запланированный осмотр",
        )
    exam.actual_date = payload.actual_date
    exam.conclusion = payload.conclusion
    exam.health_group = payload.health_group
    exam.recommendations = payload.recommendations
    exam.exam_status_id = completed_status_id
    commit_or_conflict(db, "Не удалось закрыть осмотр")
    return get_exam_loaded(db, exam.id)
