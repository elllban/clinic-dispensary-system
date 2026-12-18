"""Initial database schema matching schema.sql

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("role_name", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("role_name"),
    )
    op.create_table(
        "specialties",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "cabinets",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("cabinet_number", sa.String(length=20), nullable=False),
        sa.Column("location", sa.String(length=100), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "exam_types",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("periodicity_months", sa.SmallInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "exam_statuses",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "service_types",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "assignment_statuses",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("surname", sa.String(length=100), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("patronymic", sa.String(length=100), nullable=True),
        sa.Column("login", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_blocked", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_users_role", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("login"),
    )
    op.create_index("idx_users_role_id", "users", ["role_id"], unique=False)

    op.create_table(
        "doctors",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("specialty_id", sa.Integer(), nullable=False),
        sa.Column("cabinet_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_doctors_user", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["specialty_id"], ["specialties.id"], name="fk_doctors_specialty", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["cabinet_id"], ["cabinets.id"], name="fk_doctors_cabinet", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("idx_doctors_specialty_id", "doctors", ["specialty_id"], unique=False)
    op.create_index("idx_doctors_cabinet_id", "doctors", ["cabinet_id"], unique=False)

    op.create_table(
        "patients",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("surname", sa.String(length=100), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("patronymic", sa.String(length=100), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("sex", sa.String(length=20), nullable=False),
        sa.Column("oms_policy", sa.String(length=32), nullable=False),
        sa.Column("snils", sa.String(length=14), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("oms_policy"),
        sa.UniqueConstraint("snils"),
    )

    op.create_table(
        "medical_services",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("service_code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=True),
        sa.Column("service_type_id", sa.Integer(), nullable=False),
        sa.Column("execution_days", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["service_type_id"],
            ["service_types.id"],
            name="fk_medical_services_type",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("service_code"),
    )
    op.create_index(
        "idx_medical_services_service_type_id", "medical_services", ["service_type_id"], unique=False
    )

    op.create_table(
        "exams",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column("exam_type_id", sa.Integer(), nullable=False),
        sa.Column("exam_status_id", sa.Integer(), nullable=False),
        sa.Column("planned_date", sa.Date(), nullable=False),
        sa.Column("actual_date", sa.Date(), nullable=True),
        sa.Column("conclusion", sa.Text(), nullable=True),
        sa.Column("health_group", sa.String(length=50), nullable=True),
        sa.Column("recommendations", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], name="fk_exams_patient", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"], name="fk_exams_doctor", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exam_type_id"], ["exam_types.id"], name="fk_exams_type", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["exam_status_id"], ["exam_statuses.id"], name="fk_exams_status", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_exams_patient_id", "exams", ["patient_id"], unique=False)
    op.create_index("idx_exams_doctor_planned_date", "exams", ["doctor_id", "planned_date"], unique=False)
    op.create_index("idx_exams_exam_type_id", "exams", ["exam_type_id"], unique=False)
    op.create_index("idx_exams_exam_status_id", "exams", ["exam_status_id"], unique=False)

    op.create_table(
        "assignments",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("assignment_status_id", sa.Integer(), nullable=False),
        sa.Column("assigned_date", sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(
            ["patient_id"], ["patients.id"], name="fk_assignments_patient", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"], ["doctors.id"], name="fk_assignments_doctor", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["service_id"], ["medical_services.id"], name="fk_assignments_service", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["assignment_status_id"],
            ["assignment_statuses.id"],
            name="fk_assignments_status",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_assignments_patient_id", "assignments", ["patient_id"], unique=False)
    op.create_index("idx_assignments_doctor_id", "assignments", ["doctor_id"], unique=False)
    op.create_index("idx_assignments_service_id", "assignments", ["service_id"], unique=False)
    op.create_index("idx_assignments_status_id", "assignments", ["assignment_status_id"], unique=False)
    op.create_index("idx_assignments_assigned_date", "assignments", ["assigned_date"], unique=False)


def downgrade() -> None:
    op.drop_table("assignments")
    op.drop_table("exams")
    op.drop_table("medical_services")
    op.drop_table("patients")
    op.drop_table("doctors")
    op.drop_table("users")
    op.drop_table("assignment_statuses")
    op.drop_table("service_types")
    op.drop_table("exam_statuses")
    op.drop_table("exam_types")
    op.drop_table("cabinets")
    op.drop_table("specialties")
    op.drop_table("roles")
