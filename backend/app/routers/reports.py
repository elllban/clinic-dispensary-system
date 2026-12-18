from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_clinical_user
from app.models import (
    AssignmentStatus,
    ExamType,
    Patient,
    ServiceType,
    User,
)
from app.schemas import AssignmentReport, DueDispensaryReport, ExamReport
from app.services.common import get_doctor_loaded
from app.services.pdf import (
    build_assignments_report_pdf,
    build_due_dispensary_pdf,
    build_exams_report_pdf,
)
from app.services.reports import (
    add_months as add_months,
)
from app.services.reports import (
    build_assignments_report,
    build_due_dispensary_report,
    build_exams_report,
)

router = APIRouter(prefix="/api/reports", tags=["Отчёты"])


def _person_name(surname: str, first_name: str, patronymic: str | None) -> str:
    return " ".join(part for part in (surname, first_name, patronymic) if part)


def _pdf_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


def _report_pdf(content_builder, filename: str) -> Response:
    try:
        content = content_builder()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc
    return _pdf_response(content, filename)


def _doctor_filter_label(db: Session, doctor_id: int) -> tuple[str, str]:
    doctor = get_doctor_loaded(db, doctor_id)
    if doctor is None:
        return "Врач", f"ID {doctor_id}"
    return "Врач", _person_name(
        doctor.user.surname, doctor.user.first_name, doctor.user.patronymic
    )


def _name_filter_label(
    db: Session, model, object_id: int, label: str, name_attr: str = "name"
) -> tuple[str, str]:
    obj = db.get(model, object_id)
    if obj is None:
        return label, f"ID {object_id}"
    return label, getattr(obj, name_attr)


@router.get("/due-dispensary", response_model=DueDispensaryReport)
def due_dispensary_report(
    date_from: date = Query(...),
    date_to: date = Query(...),
    exam_type_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> DueDispensaryReport:
    return build_due_dispensary_report(
        db,
        date_from=date_from,
        date_to=date_to,
        exam_type_id=exam_type_id,
        limit=limit,
        offset=offset,
    )


@router.get("/due-dispensary/pdf")
def due_dispensary_report_pdf(
    date_from: date = Query(...),
    date_to: date = Query(...),
    exam_type_id: int | None = Query(default=None, gt=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Response:
    report = build_due_dispensary_report(
        db,
        date_from=date_from,
        date_to=date_to,
        exam_type_id=exam_type_id,
        limit=None,
    )
    filename = f"due_dispensary_report_{date_from.isoformat()}_{date_to.isoformat()}.pdf"
    return _report_pdf(
        lambda: build_due_dispensary_pdf(report),
        filename,
    )


@router.get("/exams", response_model=ExamReport)
def exams_report(
    date_from: date = Query(...),
    date_to: date = Query(...),
    exam_type_id: int | None = Query(default=None, gt=0),
    doctor_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> ExamReport:
    return build_exams_report(
        db,
        date_from=date_from,
        date_to=date_to,
        exam_type_id=exam_type_id,
        doctor_id=doctor_id,
        limit=limit,
        offset=offset,
    )


@router.get("/exams/pdf")
def exams_report_pdf(
    date_from: date = Query(...),
    date_to: date = Query(...),
    exam_type_id: int | None = Query(default=None, gt=0),
    doctor_id: int | None = Query(default=None, gt=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Response:
    report = build_exams_report(
        db,
        date_from=date_from,
        date_to=date_to,
        exam_type_id=exam_type_id,
        doctor_id=doctor_id,
        limit=None,
    )
    filters: list[tuple[str, str]] = []
    if exam_type_id is not None:
        filters.append(
            _name_filter_label(db, ExamType, exam_type_id, "Вид осмотра")
        )
    if doctor_id is not None:
        filters.append(_doctor_filter_label(db, doctor_id))
    filename = f"exams_report_{date_from.isoformat()}_{date_to.isoformat()}.pdf"
    return _report_pdf(lambda: build_exams_report_pdf(report, filters), filename)


@router.get("/assignments", response_model=AssignmentReport)
def assignments_report(
    date_from: date = Query(...),
    date_to: date = Query(...),
    doctor_id: int | None = Query(default=None, gt=0),
    patient_id: int | None = Query(default=None, gt=0),
    service_type_id: int | None = Query(default=None, gt=0),
    assignment_status_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> AssignmentReport:
    return build_assignments_report(
        db,
        date_from=date_from,
        date_to=date_to,
        doctor_id=doctor_id,
        patient_id=patient_id,
        service_type_id=service_type_id,
        assignment_status_id=assignment_status_id,
        limit=limit,
        offset=offset,
    )


@router.get("/assignments/pdf")
def assignments_report_pdf(
    date_from: date = Query(...),
    date_to: date = Query(...),
    doctor_id: int | None = Query(default=None, gt=0),
    patient_id: int | None = Query(default=None, gt=0),
    service_type_id: int | None = Query(default=None, gt=0),
    assignment_status_id: int | None = Query(default=None, gt=0),
    _: User = Depends(get_clinical_user),
    db: Session = Depends(get_db),
) -> Response:
    report = build_assignments_report(
        db,
        date_from=date_from,
        date_to=date_to,
        doctor_id=doctor_id,
        patient_id=patient_id,
        service_type_id=service_type_id,
        assignment_status_id=assignment_status_id,
        limit=None,
    )
    filters: list[tuple[str, str]] = []
    if doctor_id is not None:
        filters.append(_doctor_filter_label(db, doctor_id))
    if patient_id is not None:
        patient = db.get(Patient, patient_id)
        if patient is None:
            filters.append(("Пациент", f"ID {patient_id}"))
        else:
            filters.append(
                (
                    "Пациент",
                    _person_name(
                        patient.surname, patient.first_name, patient.patronymic
                    ),
                )
            )
    if service_type_id is not None:
        filters.append(
            _name_filter_label(db, ServiceType, service_type_id, "Тип услуги")
        )
    if assignment_status_id is not None:
        filters.append(
            _name_filter_label(
                db,
                AssignmentStatus,
                assignment_status_id,
                "Статус назначения",
            )
        )
    filename = f"assignments_report_{date_from.isoformat()}_{date_to.isoformat()}.pdf"
    return _report_pdf(lambda: build_assignments_report_pdf(report, filters), filename)
