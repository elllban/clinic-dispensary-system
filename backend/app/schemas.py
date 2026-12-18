from datetime import date

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    @field_validator("*", mode="before")
    @classmethod
    def empty_strings_to_none(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if value == "":
                return None
        return value


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(BaseModel):
    message: str


class Page[T](BaseModel):
    items: list[T]
    total: int


class LoginRequest(InputModel):
    login: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class RoleOut(ORMModel):
    id: int
    role_name: str


class UserBrief(ORMModel):
    id: int
    surname: str
    first_name: str
    patronymic: str | None
    login: str

    @computed_field
    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.surname, self.first_name, self.patronymic) if p)


class UserOut(UserBrief):
    role_id: int
    role: RoleOut
    is_blocked: bool


class UserCreate(InputModel):
    role_id: int = Field(gt=0)
    surname: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)
    login: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    is_blocked: bool = False


class UserUpdate(InputModel):
    role_id: int = Field(gt=0)
    surname: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)
    login: str = Field(min_length=1, max_length=64)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_blocked: bool


class SpecialtyOut(ORMModel):
    id: int
    name: str


class SpecialtyPayload(InputModel):
    name: str = Field(min_length=1, max_length=120)


class CabinetOut(ORMModel):
    id: int
    cabinet_number: str
    location: str | None


class CabinetPayload(InputModel):
    cabinet_number: str = Field(min_length=1, max_length=20)
    location: str | None = Field(default=None, max_length=100)


class ExamTypeOut(ORMModel):
    id: int
    name: str
    periodicity_months: int


class ExamTypePayload(InputModel):
    name: str = Field(min_length=1, max_length=100)
    periodicity_months: int = Field(ge=1, le=32767)


class ExamStatusOut(ORMModel):
    id: int
    name: str


class ServiceTypeOut(ORMModel):
    id: int
    name: str


class AssignmentStatusOut(ORMModel):
    id: int
    name: str


class MedicalServiceOut(ORMModel):
    id: int
    service_code: str
    name: str | None
    service_type_id: int
    execution_days: int
    service_type: ServiceTypeOut


class MedicalServicePayload(InputModel):
    service_code: str = Field(min_length=1, max_length=30)
    name: str | None = Field(default=None, max_length=150)
    service_type_id: int = Field(gt=0)
    execution_days: int = Field(ge=1, le=32767)


class DoctorBrief(ORMModel):
    id: int
    user_id: int
    specialty_id: int
    cabinet_id: int
    user: UserBrief
    specialty: SpecialtyOut
    cabinet: CabinetOut

    @computed_field
    @property
    def full_name(self) -> str:
        return self.user.full_name


class DoctorPayload(InputModel):
    user_id: int = Field(gt=0)
    specialty_id: int = Field(gt=0)
    cabinet_id: int = Field(gt=0)


class PatientBrief(ORMModel):
    id: int
    surname: str
    first_name: str
    patronymic: str | None
    birth_date: date

    @computed_field
    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.surname, self.first_name, self.patronymic) if p)


class PatientOut(PatientBrief):
    sex: str
    oms_policy: str
    snils: str | None
    address: str | None
    phone: str | None
    email: str | None


class PatientPayload(InputModel):
    surname: str = Field(min_length=1, max_length=100)
    first_name: str = Field(min_length=1, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)
    birth_date: date
    sex: str = Field(min_length=1, max_length=20)
    oms_policy: str = Field(min_length=1, max_length=32)
    snils: str | None = Field(default=None, max_length=14)
    address: str | None = Field(default=None)
    phone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=254)

    @field_validator("birth_date")
    @classmethod
    def birth_date_not_in_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("Дата рождения не может быть в будущем")
        return value


class PatientCreate(PatientPayload):
    pass


class PatientUpdate(PatientPayload):
    pass


class ExamOut(ORMModel):
    id: int
    patient_id: int
    doctor_id: int
    exam_type_id: int
    exam_status_id: int
    planned_date: date
    actual_date: date | None
    conclusion: str | None
    health_group: str | None
    recommendations: str | None
    patient: PatientBrief
    doctor: DoctorBrief
    exam_type: ExamTypeOut
    exam_status: ExamStatusOut


class ExamCreate(InputModel):
    patient_id: int = Field(gt=0)
    doctor_id: int = Field(gt=0)
    exam_type_id: int = Field(gt=0)
    planned_date: date


class ExamUpdate(InputModel):
    doctor_id: int = Field(gt=0)
    exam_type_id: int = Field(gt=0)
    planned_date: date


class ExamComplete(InputModel):
    actual_date: date
    conclusion: str = Field(min_length=1)
    health_group: str | None = Field(default=None, max_length=50)
    recommendations: str | None = Field(default=None)


class AssignmentOut(ORMModel):
    id: int
    patient_id: int
    doctor_id: int
    service_id: int
    assignment_status_id: int
    assigned_date: date | None
    patient: PatientBrief
    doctor: DoctorBrief
    service: MedicalServiceOut
    assignment_status: AssignmentStatusOut


class AssignmentCreate(InputModel):
    patient_id: int = Field(gt=0)
    service_id: int = Field(gt=0)
    assignment_status_id: int | None = Field(default=None, gt=0)
    assigned_date: date | None = None


class AssignmentUpdate(InputModel):
    service_id: int = Field(gt=0)
    assignment_status_id: int = Field(gt=0)
    assigned_date: date | None = None


class PatientHistory(BaseModel):
    patient: PatientOut
    exams: list[ExamOut]
    assignments: list[AssignmentOut]


class DueDispensaryItem(BaseModel):
    patient: PatientOut
    last_exam_date: date | None
    next_due_date: date | None
    status: str
    planned_exam_date: date | None
    planned_doctor_name: str | None


class DueDispensaryReport(BaseModel):
    date_from: date
    date_to: date
    exam_type: ExamTypeOut
    items: list[DueDispensaryItem]
    total: int


class ExamReportSummary(BaseModel):
    total: int
    completed: int
    unfinished: int
    planned: int
    no_show: int


class ExamReport(BaseModel):
    date_from: date
    date_to: date
    summary: ExamReportSummary
    items: list[ExamOut]
    total: int


class StatusCount(BaseModel):
    status_id: int
    status_name: str
    count: int


class AssignmentReportSummary(BaseModel):
    total: int
    by_status: list[StatusCount]
    undated_count: int


class AssignmentReport(BaseModel):
    date_from: date
    date_to: date
    summary: AssignmentReportSummary
    items: list[AssignmentOut]
    total: int
