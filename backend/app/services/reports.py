import calendar
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants import (
    EXAM_STATUS_COMPLETED,
    EXAM_STATUS_NO_SHOW,
    EXAM_STATUS_PLANNED,
    EXAM_TYPE_DISPENSARY,
)
from app.models import (
    Assignment,
    AssignmentStatus,
    Exam,
    ExamStatus,
    ExamType,
    MedicalService,
    Patient,
)
from app.schemas import (
    AssignmentReport,
    AssignmentReportSummary,
    DueDispensaryItem,
    DueDispensaryReport,
    ExamReport,
    ExamReportSummary,
    StatusCount,
)
from app.services.common import (
    ASSIGNMENT_LOAD_OPTIONS,
    EXAM_LOAD_OPTIONS,
    lookup_id_by_name,
)


def add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def validate_period(date_from: date, date_to: date) -> None:
    if date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail="Начало периода не может быть позже окончания",
        )


def _person_name(surname: str, first_name: str, patronymic: str | None) -> str:
    return " ".join(part for part in (surname, first_name, patronymic) if part)


def build_due_dispensary_report(
    db: Session,
    date_from: date,
    date_to: date,
    exam_type_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> DueDispensaryReport:
    validate_period(date_from, date_to)
    if exam_type_id is not None:
        exam_type = db.get(ExamType, exam_type_id)
        if exam_type is None:
            raise HTTPException(
                status_code=422,
                detail="Указанный вид осмотра не найден",
            )
    else:
        exam_type = db.scalar(
            select(ExamType).where(ExamType.name == EXAM_TYPE_DISPENSARY)
        )
        if exam_type is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Вид осмотра «Диспансеризация» не настроен. "
                    "Создайте его в справочнике видов осмотров или выберите вид осмотра."
                ),
            )

    completed_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_COMPLETED, "Статус осмотра"
    )
    planned_status_id = lookup_id_by_name(
        db, ExamStatus, EXAM_STATUS_PLANNED, "Статус осмотра"
    )

    last_rows = db.execute(
        select(
            Exam.patient_id,
            func.max(func.coalesce(Exam.actual_date, Exam.planned_date)),
        )
        .where(
            Exam.exam_type_id == exam_type.id,
            Exam.exam_status_id == completed_status_id,
        )
        .group_by(Exam.patient_id)
    ).all()
    last_dates = {patient_id: last_date for patient_id, last_date in last_rows}

    planned_rows = list(
        db.scalars(
            select(Exam)
            .options(*EXAM_LOAD_OPTIONS)
            .where(
                Exam.exam_type_id == exam_type.id,
                Exam.exam_status_id == planned_status_id,
                Exam.planned_date >= date_from,
            )
            .order_by(Exam.planned_date, Exam.id)
        )
    )
    planned_by_patient: dict[int, Exam] = {}
    for exam in planned_rows:
        planned_by_patient.setdefault(exam.patient_id, exam)

    patients = list(
        db.scalars(select(Patient).order_by(Patient.surname, Patient.first_name, Patient.id))
    )
    due_items: list[DueDispensaryItem] = []
    for patient in patients:
        last_date = last_dates.get(patient.id)
        planned = planned_by_patient.get(patient.id)
        planned_doctor_name = None
        if planned is not None:
            planned_doctor = planned.doctor
            planned_doctor_name = _person_name(
                planned_doctor.user.surname,
                planned_doctor.user.first_name,
                planned_doctor.user.patronymic,
            )
        if last_date is None:
            due_status = "never"
            next_due_date = None
        else:
            next_due_date = add_months(last_date, exam_type.periodicity_months)
            if next_due_date > date_to:
                continue
            due_status = "overdue" if next_due_date < date_from else "due"
        due_items.append(
            DueDispensaryItem(
                patient=patient,
                last_exam_date=last_date,
                next_due_date=next_due_date,
                status=due_status,
                planned_exam_date=planned.planned_date if planned else None,
                planned_doctor_name=planned_doctor_name,
            )
        )

    due_items.sort(
        key=lambda item: (
            item.next_due_date is not None,
            item.next_due_date or date.min,
            item.patient.full_name,
        )
    )
    page_items = due_items if limit is None else due_items[offset : offset + limit]
    return DueDispensaryReport(
        date_from=date_from,
        date_to=date_to,
        exam_type=exam_type,
        items=page_items,
        total=len(due_items),
    )


def build_exams_report(
    db: Session,
    date_from: date,
    date_to: date,
    exam_type_id: int | None = None,
    doctor_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> ExamReport:
    validate_period(date_from, date_to)
    conditions = [Exam.planned_date >= date_from, Exam.planned_date <= date_to]
    if exam_type_id:
        conditions.append(Exam.exam_type_id == exam_type_id)
    if doctor_id:
        conditions.append(Exam.doctor_id == doctor_id)

    count_rows = db.execute(
        select(ExamStatus.name, func.count(Exam.id))
        .select_from(Exam)
        .join(ExamStatus, Exam.exam_status_id == ExamStatus.id)
        .where(*conditions)
        .group_by(ExamStatus.name)
    ).all()
    counts = {name: count for name, count in count_rows}
    total = sum(counts.values())
    completed = counts.get(EXAM_STATUS_COMPLETED, 0)
    planned = counts.get(EXAM_STATUS_PLANNED, 0)
    no_show = counts.get(EXAM_STATUS_NO_SHOW, 0)
    summary = ExamReportSummary(
        total=total,
        completed=completed,
        unfinished=total - completed,
        planned=planned,
        no_show=no_show,
    )
    query = (
        select(Exam)
        .options(*EXAM_LOAD_OPTIONS)
        .where(*conditions)
        .order_by(Exam.planned_date, Exam.id)
    )
    if limit is not None:
        query = query.limit(limit).offset(offset)
    items = list(db.scalars(query))
    return ExamReport(
        date_from=date_from,
        date_to=date_to,
        summary=summary,
        items=items,
        total=total,
    )


def build_assignments_report(
    db: Session,
    date_from: date,
    date_to: date,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    service_type_id: int | None = None,
    assignment_status_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> AssignmentReport:
    validate_period(date_from, date_to)
    base_conditions = []
    if doctor_id:
        base_conditions.append(Assignment.doctor_id == doctor_id)
    if patient_id:
        base_conditions.append(Assignment.patient_id == patient_id)
    if service_type_id:
        base_conditions.append(
            Assignment.service.has(MedicalService.service_type_id == service_type_id)
        )
    if assignment_status_id:
        base_conditions.append(Assignment.assignment_status_id == assignment_status_id)

    conditions = [
        *base_conditions,
        Assignment.assigned_date >= date_from,
        Assignment.assigned_date <= date_to,
    ]

    total = db.scalar(select(func.count()).select_from(Assignment).where(*conditions)) or 0
    undated_count = (
        db.scalar(
            select(func.count())
            .select_from(Assignment)
            .where(*base_conditions, Assignment.assigned_date.is_(None))
        )
        or 0
    )
    status_rows = db.execute(
        select(AssignmentStatus.id, AssignmentStatus.name, func.count(Assignment.id))
        .select_from(Assignment)
        .join(AssignmentStatus, Assignment.assignment_status_id == AssignmentStatus.id)
        .where(*conditions)
        .group_by(AssignmentStatus.id, AssignmentStatus.name)
        .order_by(AssignmentStatus.id)
    ).all()
    by_status = [
        StatusCount(status_id=status_id, status_name=name, count=count)
        for status_id, name, count in status_rows
    ]
    query = (
        select(Assignment)
        .options(*ASSIGNMENT_LOAD_OPTIONS)
        .where(*conditions)
        .order_by(Assignment.assigned_date.desc(), Assignment.id.desc())
    )
    if limit is not None:
        query = query.limit(limit).offset(offset)
    items = list(db.scalars(query))
    return AssignmentReport(
        date_from=date_from,
        date_to=date_to,
        summary=AssignmentReportSummary(
            total=total, by_status=by_status, undated_count=undated_count
        ),
        items=items,
        total=total,
    )
