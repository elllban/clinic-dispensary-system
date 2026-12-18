from datetime import date
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    role_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    users: Mapped[list["User"]] = relationship(back_populates="role", passive_deletes=True)


class Specialty(Base):
    __tablename__ = "specialties"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)

    doctors: Mapped[list["Doctor"]] = relationship(back_populates="specialty", passive_deletes=True)


class Cabinet(Base):
    __tablename__ = "cabinets"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    cabinet_number: Mapped[str] = mapped_column(String(20), nullable=False)
    location: Mapped[str | None] = mapped_column(String(100), nullable=True)

    doctors: Mapped[list["Doctor"]] = relationship(back_populates="cabinet", passive_deletes=True)


class ExamType(Base):
    __tablename__ = "exam_types"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    periodicity_months: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    exams: Mapped[list["Exam"]] = relationship(back_populates="exam_type", passive_deletes=True)


class ExamStatus(Base):
    __tablename__ = "exam_statuses"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    exams: Mapped[list["Exam"]] = relationship(back_populates="exam_status", passive_deletes=True)


class ServiceType(Base):
    __tablename__ = "service_types"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    medical_services: Mapped[list["MedicalService"]] = relationship(
        back_populates="service_type", passive_deletes=True
    )


class AssignmentStatus(Base):
    __tablename__ = "assignment_statuses"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="assignment_status", passive_deletes=True
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_users_role", ondelete="RESTRICT"),
        Index("idx_users_role_id", "role_id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    role_id: Mapped[int] = mapped_column(Integer, nullable=False)
    surname: Mapped[str] = mapped_column(String(100), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    patronymic: Mapped[str | None] = mapped_column(String(100), nullable=True)
    login: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False)

    role: Mapped["Role"] = relationship(back_populates="users")
    doctor: Mapped[Optional["Doctor"]] = relationship(back_populates="user", uselist=False)


class Doctor(Base):
    __tablename__ = "doctors"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_doctors_user", ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["specialty_id"],
            ["specialties.id"],
            name="fk_doctors_specialty",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["cabinet_id"], ["cabinets.id"], name="fk_doctors_cabinet", ondelete="RESTRICT"
        ),
        Index("idx_doctors_specialty_id", "specialty_id"),
        Index("idx_doctors_cabinet_id", "cabinet_id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    specialty_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cabinet_id: Mapped[int] = mapped_column(Integer, nullable=False)

    user: Mapped["User"] = relationship(back_populates="doctor")
    specialty: Mapped["Specialty"] = relationship(back_populates="doctors")
    cabinet: Mapped["Cabinet"] = relationship(back_populates="doctors")
    exams: Mapped[list["Exam"]] = relationship(back_populates="doctor", passive_deletes=True)
    assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="doctor", passive_deletes=True
    )


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    surname: Mapped[str] = mapped_column(String(100), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    patronymic: Mapped[str | None] = mapped_column(String(100), nullable=True)
    birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    sex: Mapped[str] = mapped_column(String(20), nullable=False)
    oms_policy: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    snils: Mapped[str | None] = mapped_column(String(14), nullable=True, unique=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)

    exams: Mapped[list["Exam"]] = relationship(back_populates="patient", passive_deletes=True)
    assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="patient", passive_deletes=True
    )


class MedicalService(Base):
    __tablename__ = "medical_services"
    __table_args__ = (
        ForeignKeyConstraint(
            ["service_type_id"],
            ["service_types.id"],
            name="fk_medical_services_type",
            ondelete="RESTRICT",
        ),
        Index("idx_medical_services_service_type_id", "service_type_id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    service_code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    service_type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    execution_days: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    service_type: Mapped["ServiceType"] = relationship(back_populates="medical_services")
    assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="service", passive_deletes=True
    )


class Exam(Base):
    __tablename__ = "exams"
    __table_args__ = (
        ForeignKeyConstraint(["patient_id"], ["patients.id"], name="fk_exams_patient", ondelete="RESTRICT"),
        ForeignKeyConstraint(["doctor_id"], ["doctors.id"], name="fk_exams_doctor", ondelete="RESTRICT"),
        ForeignKeyConstraint(["exam_type_id"], ["exam_types.id"], name="fk_exams_type", ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["exam_status_id"], ["exam_statuses.id"], name="fk_exams_status", ondelete="RESTRICT"
        ),
        Index("idx_exams_patient_id", "patient_id"),
        Index("idx_exams_doctor_planned_date", "doctor_id", "planned_date"),
        Index("idx_exams_exam_type_id", "exam_type_id"),
        Index("idx_exams_exam_status_id", "exam_status_id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    patient_id: Mapped[int] = mapped_column(Integer, nullable=False)
    doctor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    exam_type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    exam_status_id: Mapped[int] = mapped_column(Integer, nullable=False)
    planned_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    conclusion: Mapped[str | None] = mapped_column(Text, nullable=True)
    health_group: Mapped[str | None] = mapped_column(String(50), nullable=True)
    recommendations: Mapped[str | None] = mapped_column(Text, nullable=True)

    patient: Mapped["Patient"] = relationship(back_populates="exams")
    doctor: Mapped["Doctor"] = relationship(back_populates="exams")
    exam_type: Mapped["ExamType"] = relationship(back_populates="exams")
    exam_status: Mapped["ExamStatus"] = relationship(back_populates="exams")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["patient_id"], ["patients.id"], name="fk_assignments_patient", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["doctor_id"], ["doctors.id"], name="fk_assignments_doctor", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["service_id"], ["medical_services.id"], name="fk_assignments_service", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["assignment_status_id"],
            ["assignment_statuses.id"],
            name="fk_assignments_status",
            ondelete="RESTRICT",
        ),
        Index("idx_assignments_patient_id", "patient_id"),
        Index("idx_assignments_doctor_id", "doctor_id"),
        Index("idx_assignments_service_id", "service_id"),
        Index("idx_assignments_status_id", "assignment_status_id"),
        Index("idx_assignments_assigned_date", "assigned_date"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(always=False), primary_key=True)
    patient_id: Mapped[int] = mapped_column(Integer, nullable=False)
    doctor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    service_id: Mapped[int] = mapped_column(Integer, nullable=False)
    assignment_status_id: Mapped[int] = mapped_column(Integer, nullable=False)
    assigned_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    patient: Mapped["Patient"] = relationship(back_populates="assignments")
    doctor: Mapped["Doctor"] = relationship(back_populates="assignments")
    service: Mapped["MedicalService"] = relationship(back_populates="assignments")
    assignment_status: Mapped["AssignmentStatus"] = relationship(back_populates="assignments")
