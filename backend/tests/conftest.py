import os
from pathlib import Path

import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

TEST_SECRET = "test-secret-key-for-clinic-tests-only"


def _prepare_test_database_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    base = os.environ.get("DATABASE_URL")
    if base:
        parsed = make_url(base)
        return parsed.set(database=f"{parsed.database}_test").render_as_string(
            hide_password=False
        )
    return "postgresql+psycopg://clinic:clinic_dev_password@localhost:5432/clinic_db_test"


TEST_DATABASE_URL = _prepare_test_database_url()
_parsed = make_url(TEST_DATABASE_URL)
_db_name = _parsed.database
_conninfo = {
    "host": _parsed.host or "localhost",
    "port": _parsed.port or 5432,
    "user": _parsed.username,
    "password": _parsed.password,
    "dbname": "postgres",
}

with psycopg.connect(**_conninfo, autocommit=True) as _admin_conn:
    _admin_conn.execute(f'DROP DATABASE IF EXISTS "{_db_name}" WITH (FORCE)')
    _admin_conn.execute(f'CREATE DATABASE "{_db_name}"')

os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SECRET_KEY"] = TEST_SECRET
os.environ["COOKIE_SECURE"] = "false"

from alembic.config import Config  # noqa: E402

from alembic import command  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]
_alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
_alembic_config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
command.upgrade(_alembic_config, "head")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AssignmentStatus,
    Cabinet,
    Doctor,
    ExamStatus,
    ExamType,
    MedicalService,
    Role,
    ServiceType,
    Specialty,
    User,
)
from app.security import hash_password  # noqa: E402

DATA_TABLES = (
    "assignments",
    "exams",
    "doctors",
    "users",
    "patients",
    "medical_services",
    "specialties",
    "cabinets",
    "exam_types",
)


@pytest.fixture(autouse=True)
def clean_data():
    yield
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE TABLE "
                + ", ".join(DATA_TABLES)
                + " RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture
def db() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def create_user_direct(
    db: Session,
    role_name: str,
    login: str,
    password: str = "password123",
    *,
    is_blocked: bool = False,
    surname: str = "Тестов",
    first_name: str = "Тест",
    patronymic: str | None = "Тестович",
) -> User:
    role_id = db.scalar(select(Role.id).where(Role.role_name == role_name))
    assert role_id is not None
    user = User(
        role_id=role_id,
        surname=surname,
        first_name=first_name,
        patronymic=patronymic,
        login=login,
        password_hash=hash_password(password),
        is_blocked=is_blocked,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login(client: TestClient, login_name: str, password: str = "password123"):
    return client.post(
        "/api/auth/login", json={"login": login_name, "password": password}
    )


@pytest.fixture
def refs(db: Session) -> dict:
    exam_statuses = {
        obj.name: obj.id for obj in db.scalars(select(ExamStatus)).all()
    }
    assignment_statuses = {
        obj.name: obj.id for obj in db.scalars(select(AssignmentStatus)).all()
    }
    service_types = {
        obj.name: obj.id for obj in db.scalars(select(ServiceType)).all()
    }
    roles = {obj.role_name: obj.id for obj in db.scalars(select(Role)).all()}

    therapist = Specialty(name="Терапевт")
    cardiologist = Specialty(name="Кардиолог")
    cabinet_101 = Cabinet(cabinet_number="101", location="1 этаж")
    cabinet_202 = Cabinet(cabinet_number="202", location="2 этаж")
    dispensary = ExamType(name="Диспансеризация", periodicity_months=12)
    checkup = ExamType(name="Профилактический осмотр", periodicity_months=12)
    blood = MedicalService(
        service_code="LAB-001",
        name="Общий анализ крови",
        service_type_id=service_types["анализ"],
        execution_days=1,
    )
    ecg = MedicalService(
        service_code="PROC-001",
        name="Электрокардиография",
        service_type_id=service_types["процедура"],
        execution_days=1,
    )
    db.add_all(
        [therapist, cardiologist, cabinet_101, cabinet_202, dispensary, checkup, blood, ecg]
    )
    db.commit()
    return {
        "roles": roles,
        "exam_statuses": exam_statuses,
        "assignment_statuses": assignment_statuses,
        "service_types": service_types,
        "specialties": {"Терапевт": therapist.id, "Кардиолог": cardiologist.id},
        "cabinets": {"101": cabinet_101.id, "202": cabinet_202.id},
        "exam_types": {
            "Диспансеризация": dispensary.id,
            "Профилактический осмотр": checkup.id,
        },
        "services": {"LAB-001": blood.id, "PROC-001": ecg.id},
    }


def create_doctor_direct(
    db: Session,
    refs: dict,
    login_name: str,
    *,
    specialty: str = "Терапевт",
    cabinet: str = "101",
):
    user = create_user_direct(
        db,
        "медработник",
        login_name,
        surname="Врач",
        first_name=login_name,
        patronymic="Тестович",
    )
    doctor = Doctor(
        user_id=user.id,
        specialty_id=refs["specialties"][specialty],
        cabinet_id=refs["cabinets"][cabinet],
    )
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    return user, doctor
