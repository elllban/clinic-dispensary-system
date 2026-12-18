from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ROLE_REGISTRAR, get_clinical_user, get_doctor_user, require_roles
from app.models import Assignment, Exam, Patient, User
from app.schemas import (
    Page,
    PatientCreate,
    PatientHistory,
    PatientOut,
    PatientUpdate,
)
from app.services.common import (
    ASSIGNMENT_LOAD_OPTIONS,
    EXAM_LOAD_OPTIONS,
    commit_or_conflict,
    get_or_404,
)
from app.services.pdf import build_patient_summary_pdf

router = APIRouter(prefix="/api/patients", tags=["Пациенты"])

registrar_only = require_roles(ROLE_REGISTRAR)


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _ensure_unique_patient(
    db: Session,
    oms_policy: str,
    snils: str | None,
    exclude_patient_id: int | None = None,
) -> None:
    query = select(Patient.id).where(Patient.oms_policy == oms_policy)
    if exclude_patient_id is not None:
        query = query.where(Patient.id != exclude_patient_id)
    if db.scalar(query) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пациент с таким полисом ОМС уже зарегистрирован",
        )
    if snils is not None:
        query = select(Patient.id).where(Patient.snils == snils)
        if exclude_patient_id is not None:
            query = query.where(Patient.id != exclude_patient_id)
        if db.scalar(query) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Пациент с таким СНИЛС уже зарегистрирован",
            )


def _apply_patient_payload(patient: Patient, payload: PatientCreate | PatientUpdate) -> None:
    patient.surname = payload.surname
    patient.first_name = payload.first_name
    patient.patronymic = payload.patronymic
    patient.birth_date = payload.birth_date
    patient.sex = payload.sex
    patient.oms_policy = payload.oms_policy
    patient.snils = payload.snils
    patient.address = payload.address
    patient.phone = payload.phone
    patient.email = payload.email


@router.get("", response_model=Page[PatientOut])
def list_patients(
    q: str | None = Query(default=None, max_length=100),
    surname: str | None = Query(default=None, max_length=100),
    first_name: str | None = Query(default=None, max_length=100),
    patronymic: str | None = Query(default=None, max_length=100),
    birth_date: str | None = Query(default=None),
    oms_policy: str | None = Query(default=None, max_length=32),
    snils: str | None = Query(default=None, max_length=14),
    phone: str | None = Query(default=None, max_length=20),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Page[PatientOut]:
    conditions = []
    if q:
        pattern = _like(q)
        conditions.append(
            or_(
                Patient.surname.ilike(pattern, escape="\\"),
                Patient.first_name.ilike(pattern, escape="\\"),
                Patient.patronymic.ilike(pattern, escape="\\"),
                Patient.oms_policy.ilike(pattern, escape="\\"),
                Patient.snils.ilike(pattern, escape="\\"),
                Patient.phone.ilike(pattern, escape="\\"),
                Patient.email.ilike(pattern, escape="\\"),
            )
        )
    for column, value in (
        (Patient.surname, surname),
        (Patient.first_name, first_name),
        (Patient.patronymic, patronymic),
        (Patient.oms_policy, oms_policy),
        (Patient.snils, snils),
        (Patient.phone, phone),
    ):
        if value:
            conditions.append(column.ilike(_like(value), escape="\\"))
    if birth_date:
        try:
            parsed_birth_date = date.fromisoformat(birth_date)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail="Дата рождения должна быть в формате ГГГГ-ММ-ДД",
            ) from None
        conditions.append(Patient.birth_date == parsed_birth_date)

    total = db.scalar(select(func.count()).select_from(Patient).where(*conditions)) or 0
    items = list(
        db.scalars(
            select(Patient)
            .where(*conditions)
            .order_by(Patient.surname, Patient.first_name, Patient.id)
            .limit(limit)
            .offset(offset)
        )
    )
    return Page[PatientOut](items=items, total=total)


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(
    payload: PatientCreate,
    _: User = Depends(registrar_only),
    db: Session = Depends(get_db),
) -> Patient:
    _ensure_unique_patient(db, payload.oms_policy, payload.snils)
    patient = Patient()
    _apply_patient_payload(patient, payload)
    db.add(patient)
    commit_or_conflict(db, "Не удалось зарегистрировать пациента")
    db.refresh(patient)
    return patient


@router.get("/{patient_id}/summary.pdf")
def patient_summary_pdf(
    patient_id: int,
    _: User = Depends(get_doctor_user),
    db: Session = Depends(get_db),
) -> Response:
    patient = get_or_404(db, Patient, patient_id, "Пациент")
    exams = list(
        db.scalars(
            select(Exam)
            .options(*EXAM_LOAD_OPTIONS)
            .where(Exam.patient_id == patient_id)
            .order_by(Exam.planned_date.desc(), Exam.id.desc())
        )
    )
    assignments = list(
        db.scalars(
            select(Assignment)
            .options(*ASSIGNMENT_LOAD_OPTIONS)
            .where(Assignment.patient_id == patient_id)
            .order_by(Assignment.assigned_date.desc().nullslast(), Assignment.id.desc())
        )
    )
    try:
        pdf_bytes = build_patient_summary_pdf(patient, exams, assignments)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="patient_{patient_id}_summary.pdf"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(
    patient_id: int,
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Patient:
    return get_or_404(db, Patient, patient_id, "Пациент")


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    _: User = Depends(registrar_only),
    db: Session = Depends(get_db),
) -> Patient:
    patient = get_or_404(db, Patient, patient_id, "Пациент")
    _ensure_unique_patient(db, payload.oms_policy, payload.snils, exclude_patient_id=patient_id)
    _apply_patient_payload(patient, payload)
    commit_or_conflict(db, "Не удалось сохранить данные пациента")
    db.refresh(patient)
    return patient


@router.get("/{patient_id}/history", response_model=PatientHistory)
def patient_history(
    patient_id: int,
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> PatientHistory:
    patient = get_or_404(db, Patient, patient_id, "Пациент")
    exams = list(
        db.scalars(
            select(Exam)
            .options(*EXAM_LOAD_OPTIONS)
            .where(Exam.patient_id == patient_id)
            .order_by(Exam.planned_date.desc(), Exam.id.desc())
        )
    )
    assignments = list(
        db.scalars(
            select(Assignment)
            .options(*ASSIGNMENT_LOAD_OPTIONS)
            .where(Assignment.patient_id == patient_id)
            .order_by(Assignment.assigned_date.desc().nullslast(), Assignment.id.desc())
        )
    )
    return PatientHistory(patient=patient, exams=exams, assignments=assignments)
