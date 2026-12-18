from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants import ASSIGNMENT_STATUS_ASSIGNED
from app.database import get_db
from app.deps import get_clinical_user, get_doctor_user
from app.models import (
    Assignment,
    AssignmentStatus,
    MedicalService,
    Patient,
    User,
)
from app.schemas import AssignmentCreate, AssignmentOut, AssignmentUpdate, Page
from app.services.common import (
    ASSIGNMENT_LOAD_OPTIONS,
    commit_or_conflict,
    get_assignment_loaded,
    get_or_404,
    lookup_id_by_name,
)

router = APIRouter(prefix="/api/assignments", tags=["Назначения"])


def _get_assignment_or_404(db: Session, assignment_id: int, *, lock: bool = False) -> Assignment:
    assignment = get_assignment_loaded(db, assignment_id, lock=lock)
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Назначение не найдено")
    return assignment


@router.get("", response_model=Page[AssignmentOut])
def list_assignments(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    patient_id: int | None = Query(default=None, gt=0),
    doctor_id: int | None = Query(default=None, gt=0),
    service_id: int | None = Query(default=None, gt=0),
    service_type_id: int | None = Query(default=None, gt=0),
    assignment_status_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Page[AssignmentOut]:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail="Начало периода не может быть позже окончания",
        )

    conditions = []
    if date_from:
        conditions.append(Assignment.assigned_date >= date_from)
    if date_to:
        conditions.append(Assignment.assigned_date <= date_to)
    if patient_id:
        conditions.append(Assignment.patient_id == patient_id)
    if doctor_id:
        conditions.append(Assignment.doctor_id == doctor_id)
    if service_id:
        conditions.append(Assignment.service_id == service_id)
    if service_type_id:
        conditions.append(
            Assignment.service.has(MedicalService.service_type_id == service_type_id)
        )
    if assignment_status_id:
        conditions.append(Assignment.assignment_status_id == assignment_status_id)

    total = db.scalar(select(func.count()).select_from(Assignment).where(*conditions)) or 0
    items = list(
        db.scalars(
            select(Assignment)
            .options(*ASSIGNMENT_LOAD_OPTIONS)
            .where(*conditions)
            .order_by(Assignment.assigned_date.desc().nullslast(), Assignment.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return Page[AssignmentOut](items=items, total=total)


@router.post("", response_model=AssignmentOut, status_code=201)
def create_assignment(
    payload: AssignmentCreate,
    current_user: User = Depends(get_doctor_user),
    db: Session = Depends(get_db),
) -> Assignment:
    get_or_404(db, Patient, payload.patient_id, "Пациент")
    if db.get(MedicalService, payload.service_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Указанная медицинская услуга не найдена",
        )
    if payload.assignment_status_id is not None:
        if db.get(AssignmentStatus, payload.assignment_status_id) is None:
            raise HTTPException(
                status_code=422,
                detail="Указанный статус назначения не найден",
            )
        status_id = payload.assignment_status_id
    else:
        status_id = lookup_id_by_name(
            db, AssignmentStatus, ASSIGNMENT_STATUS_ASSIGNED, "Статус назначения"
        )
    assignment = Assignment(
        patient_id=payload.patient_id,
        doctor_id=current_user.doctor.id,
        service_id=payload.service_id,
        assignment_status_id=status_id,
        assigned_date=payload.assigned_date,
    )
    db.add(assignment)
    commit_or_conflict(db, "Не удалось создать назначение")
    return get_assignment_loaded(db, assignment.id)


@router.get("/{assignment_id}", response_model=AssignmentOut)
def get_assignment(
    assignment_id: int,
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Assignment:
    return _get_assignment_or_404(db, assignment_id)


@router.put("/{assignment_id}", response_model=AssignmentOut)
def update_assignment(
    assignment_id: int,
    payload: AssignmentUpdate,
    current_user: User = Depends(get_doctor_user),
    db: Session = Depends(get_db),
) -> Assignment:
    assignment = _get_assignment_or_404(db, assignment_id, lock=True)
    if assignment.doctor_id != current_user.doctor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Изменять можно только назначения, созданные текущим врачом",
        )
    if db.get(MedicalService, payload.service_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Указанная медицинская услуга не найдена",
        )
    if db.get(AssignmentStatus, payload.assignment_status_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Указанный статус назначения не найден",
        )
    assignment.service_id = payload.service_id
    assignment.assignment_status_id = payload.assignment_status_id
    assignment.assigned_date = payload.assigned_date
    commit_or_conflict(db, "Не удалось сохранить назначение")
    return get_assignment_loaded(db, assignment.id)
