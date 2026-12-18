from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ROLE_ADMIN, get_current_user, require_roles
from app.models import (
    AssignmentStatus,
    Cabinet,
    ExamStatus,
    ExamType,
    MedicalService,
    Role,
    ServiceType,
    Specialty,
    User,
)
from app.schemas import (
    AssignmentStatusOut,
    CabinetOut,
    CabinetPayload,
    ExamStatusOut,
    ExamTypeOut,
    ExamTypePayload,
    MedicalServiceOut,
    MedicalServicePayload,
    Message,
    RoleOut,
    ServiceTypeOut,
    SpecialtyOut,
    SpecialtyPayload,
)
from app.services.common import (
    SERVICE_LOAD_OPTIONS,
    commit_or_conflict,
    delete_or_conflict,
    get_or_404,
)

router = APIRouter(prefix="/api/directories", tags=["Справочники"])

admin_only = require_roles(ROLE_ADMIN)


def ensure_unique(
    db: Session,
    model: Any,
    column: Any,
    value: Any,
    message: str,
    exclude_id: int | None = None,
) -> None:
    query = select(model.id).where(column == value)
    if exclude_id is not None:
        query = query.where(model.id != exclude_id)
    if db.scalar(query) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Role]:
    return list(db.scalars(select(Role).order_by(Role.id)))


@router.get("/specialties", response_model=list[SpecialtyOut])
def list_specialties(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Specialty]:
    return list(db.scalars(select(Specialty).order_by(Specialty.name, Specialty.id)))


@router.post("/specialties", response_model=SpecialtyOut, status_code=201)
def create_specialty(
    payload: SpecialtyPayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Specialty:
    ensure_unique(
        db,
        Specialty,
        Specialty.name,
        payload.name,
        "Специальность с таким наименованием уже существует",
    )
    obj = Specialty(name=payload.name)
    db.add(obj)
    commit_or_conflict(db, "Не удалось сохранить специальность")
    db.refresh(obj)
    return obj


@router.put("/specialties/{specialty_id}", response_model=SpecialtyOut)
def update_specialty(
    specialty_id: int,
    payload: SpecialtyPayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Specialty:
    obj = get_or_404(db, Specialty, specialty_id, "Специальность")
    ensure_unique(
        db,
        Specialty,
        Specialty.name,
        payload.name,
        "Специальность с таким наименованием уже существует",
        exclude_id=specialty_id,
    )
    obj.name = payload.name
    commit_or_conflict(db, "Не удалось сохранить специальность")
    db.refresh(obj)
    return obj


@router.delete("/specialties/{specialty_id}", response_model=Message)
def delete_specialty(
    specialty_id: int,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Message:
    obj = get_or_404(db, Specialty, specialty_id, "Специальность")
    delete_or_conflict(
        db, obj, "Невозможно удалить специальность: она используется в профилях врачей"
    )
    return Message(message="Специальность удалена")


@router.get("/cabinets", response_model=list[CabinetOut])
def list_cabinets(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Cabinet]:
    return list(db.scalars(select(Cabinet).order_by(Cabinet.cabinet_number, Cabinet.id)))


@router.post("/cabinets", response_model=CabinetOut, status_code=201)
def create_cabinet(
    payload: CabinetPayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Cabinet:
    obj = Cabinet(cabinet_number=payload.cabinet_number, location=payload.location)
    db.add(obj)
    commit_or_conflict(db, "Не удалось сохранить кабинет")
    db.refresh(obj)
    return obj


@router.put("/cabinets/{cabinet_id}", response_model=CabinetOut)
def update_cabinet(
    cabinet_id: int,
    payload: CabinetPayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Cabinet:
    obj = get_or_404(db, Cabinet, cabinet_id, "Кабинет")
    obj.cabinet_number = payload.cabinet_number
    obj.location = payload.location
    commit_or_conflict(db, "Не удалось сохранить кабинет")
    db.refresh(obj)
    return obj


@router.delete("/cabinets/{cabinet_id}", response_model=Message)
def delete_cabinet(
    cabinet_id: int,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Message:
    obj = get_or_404(db, Cabinet, cabinet_id, "Кабинет")
    delete_or_conflict(db, obj, "Невозможно удалить кабинет: он используется в профилях врачей")
    return Message(message="Кабинет удалён")


@router.get("/exam-types", response_model=list[ExamTypeOut])
def list_exam_types(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ExamType]:
    return list(db.scalars(select(ExamType).order_by(ExamType.name, ExamType.id)))


@router.post("/exam-types", response_model=ExamTypeOut, status_code=201)
def create_exam_type(
    payload: ExamTypePayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> ExamType:
    ensure_unique(
        db,
        ExamType,
        ExamType.name,
        payload.name,
        "Вид осмотра с таким наименованием уже существует",
    )
    obj = ExamType(name=payload.name, periodicity_months=payload.periodicity_months)
    db.add(obj)
    commit_or_conflict(db, "Не удалось сохранить вид осмотра")
    db.refresh(obj)
    return obj


@router.put("/exam-types/{exam_type_id}", response_model=ExamTypeOut)
def update_exam_type(
    exam_type_id: int,
    payload: ExamTypePayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> ExamType:
    obj = get_or_404(db, ExamType, exam_type_id, "Вид осмотра")
    ensure_unique(
        db,
        ExamType,
        ExamType.name,
        payload.name,
        "Вид осмотра с таким наименованием уже существует",
        exclude_id=exam_type_id,
    )
    obj.name = payload.name
    obj.periodicity_months = payload.periodicity_months
    commit_or_conflict(db, "Не удалось сохранить вид осмотра")
    db.refresh(obj)
    return obj


@router.delete("/exam-types/{exam_type_id}", response_model=Message)
def delete_exam_type(
    exam_type_id: int,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Message:
    obj = get_or_404(db, ExamType, exam_type_id, "Вид осмотра")
    delete_or_conflict(db, obj, "Невозможно удалить вид осмотра: по нему уже есть осмотры")
    return Message(message="Вид осмотра удалён")


@router.get("/exam-statuses", response_model=list[ExamStatusOut])
def list_exam_statuses(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ExamStatus]:
    return list(db.scalars(select(ExamStatus).order_by(ExamStatus.id)))


@router.get("/service-types", response_model=list[ServiceTypeOut])
def list_service_types(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ServiceType]:
    return list(db.scalars(select(ServiceType).order_by(ServiceType.id)))


@router.get("/assignment-statuses", response_model=list[AssignmentStatusOut])
def list_assignment_statuses(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[AssignmentStatus]:
    return list(db.scalars(select(AssignmentStatus).order_by(AssignmentStatus.id)))


@router.get("/medical-services", response_model=list[MedicalServiceOut])
def list_medical_services(
    service_type_id: int | None = Query(default=None, gt=0),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MedicalService]:
    query = select(MedicalService).options(*SERVICE_LOAD_OPTIONS)
    if service_type_id is not None:
        query = query.where(MedicalService.service_type_id == service_type_id)
    query = query.order_by(MedicalService.service_code, MedicalService.id)
    return list(db.scalars(query))


@router.post("/medical-services", response_model=MedicalServiceOut, status_code=201)
def create_medical_service(
    payload: MedicalServicePayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> MedicalService:
    get_or_404(db, ServiceType, payload.service_type_id, "Тип услуги")
    ensure_unique(
        db,
        MedicalService,
        MedicalService.service_code,
        payload.service_code,
        "Медицинская услуга с таким кодом уже существует",
    )
    obj = MedicalService(
        service_code=payload.service_code,
        name=payload.name,
        service_type_id=payload.service_type_id,
        execution_days=payload.execution_days,
    )
    db.add(obj)
    commit_or_conflict(db, "Не удалось сохранить медицинскую услугу")
    return db.scalar(
        select(MedicalService)
        .options(*SERVICE_LOAD_OPTIONS)
        .where(MedicalService.id == obj.id)
        .execution_options(populate_existing=True)
    )


@router.put("/medical-services/{service_id}", response_model=MedicalServiceOut)
def update_medical_service(
    service_id: int,
    payload: MedicalServicePayload,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> MedicalService:
    obj = get_or_404(db, MedicalService, service_id, "Медицинская услуга")
    get_or_404(db, ServiceType, payload.service_type_id, "Тип услуги")
    ensure_unique(
        db,
        MedicalService,
        MedicalService.service_code,
        payload.service_code,
        "Медицинская услуга с таким кодом уже существует",
        exclude_id=service_id,
    )
    obj.service_code = payload.service_code
    obj.name = payload.name
    obj.service_type_id = payload.service_type_id
    obj.execution_days = payload.execution_days
    commit_or_conflict(db, "Не удалось сохранить медицинскую услугу")
    return db.scalar(
        select(MedicalService)
        .options(*SERVICE_LOAD_OPTIONS)
        .where(MedicalService.id == obj.id)
        .execution_options(populate_existing=True)
    )


@router.delete("/medical-services/{service_id}", response_model=Message)
def delete_medical_service(
    service_id: int,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Message:
    obj = get_or_404(db, MedicalService, service_id, "Медицинская услуга")
    delete_or_conflict(
        db, obj, "Невозможно удалить медицинскую услугу: она используется в назначениях"
    )
    return Message(message="Медицинская услуга удалена")
