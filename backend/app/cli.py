import argparse
import getpass
import os
import sys
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.constants import (
    ASSIGNMENT_STATUS_ASSIGNED,
    ASSIGNMENT_STATUS_COMPLETED,
    EXAM_STATUS_COMPLETED,
    EXAM_STATUS_PLANNED,
    EXAM_TYPE_CHECKUP,
    EXAM_TYPE_DISPENSARY,
    SERVICE_TYPE_ANALYSIS,
    SERVICE_TYPE_PROCEDURE,
)
from app.database import SessionLocal
from app.deps import ROLE_ADMIN, ROLE_MEDWORKER, ROLE_REGISTRAR
from app.models import (
    Assignment,
    AssignmentStatus,
    Cabinet,
    Doctor,
    Exam,
    ExamStatus,
    ExamType,
    MedicalService,
    Patient,
    Role,
    ServiceType,
    Specialty,
    User,
)
from app.security import hash_password


def _die(message: str) -> None:
    print(f"Ошибка: {message}", file=sys.stderr)
    raise SystemExit(1)


def _resolve_password(password: str | None, env_name: str) -> str:
    value = password or os.getenv(env_name)
    if not value:
        value = getpass.getpass("Пароль: ")
        confirmation = getpass.getpass("Повторите пароль: ")
        if value != confirmation:
            _die("пароли не совпадают")
    if len(value) < 8:
        _die("пароль должен содержать не менее 8 символов")
    if len(value) > 128:
        _die("пароль слишком длинный")
    return value


def _lookup_named(db: Session, model, name: str, label: str):
    obj = db.scalar(select(model).where(model.name == name))
    if obj is None:
        _die(
            f"справочник «{label}» не инициализирован: отсутствует значение «{name}». "
            "Сначала примените миграции Alembic."
        )
    return obj


def _lookup_role(db: Session, role_name: str) -> Role:
    role = db.scalar(select(Role).where(Role.role_name == role_name))
    if role is None:
        _die(
            f"роль «{role_name}» не найдена. Сначала примените миграции Alembic."
        )
    return role


def create_admin(
    db: Session,
    login: str,
    password: str,
    surname: str = "Администратор",
    first_name: str = "Системный",
    patronymic: str | None = None,
) -> User:
    role = _lookup_role(db, ROLE_ADMIN)
    if db.scalar(select(User.id).where(User.login == login)) is not None:
        _die(f"пользователь с логином «{login}» уже существует")
    user = User(
        role_id=role.id,
        surname=surname,
        first_name=first_name,
        patronymic=patronymic or None,
        login=login,
        password_hash=hash_password(password),
        is_blocked=False,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        _die("не удалось создать администратора")
    db.refresh(user)
    return user


def _get_or_create(db: Session, model, defaults: dict | None = None, **filters):
    obj = db.scalar(select(model).filter_by(**filters))
    if obj is not None:
        return obj, False
    obj = model(**filters, **(defaults or {}))
    db.add(obj)
    db.flush()
    return obj, True


def seed_demo(
    db: Session,
    dispensary_months: int,
    checkup_months: int,
    password: str,
) -> None:
    if dispensary_months <= 0 or checkup_months <= 0:
        _die("периодичность осмотров должна быть положительным числом месяцев")
    if dispensary_months > 32767 or checkup_months > 32767:
        _die("периодичность осмотров превышает допустимое значение")
    if len(password) < 8:
        _die("пароль должен содержать не менее 8 символов")

    role_admin = _lookup_role(db, ROLE_ADMIN)
    role_registrar = _lookup_role(db, ROLE_REGISTRAR)
    role_medworker = _lookup_role(db, ROLE_MEDWORKER)
    status_planned = _lookup_named(db, ExamStatus, EXAM_STATUS_PLANNED, "Статус осмотра")
    status_completed = _lookup_named(db, ExamStatus, EXAM_STATUS_COMPLETED, "Статус осмотра")
    service_type_analysis = _lookup_named(db, ServiceType, SERVICE_TYPE_ANALYSIS, "Тип услуги")
    service_type_procedure = _lookup_named(db, ServiceType, SERVICE_TYPE_PROCEDURE, "Тип услуги")
    assignment_assigned = _lookup_named(
        db, AssignmentStatus, ASSIGNMENT_STATUS_ASSIGNED, "Статус назначения"
    )
    assignment_completed = _lookup_named(
        db, AssignmentStatus, ASSIGNMENT_STATUS_COMPLETED, "Статус назначения"
    )

    exam_types: dict[str, ExamType] = {}
    for name, months in (
        (EXAM_TYPE_DISPENSARY, dispensary_months),
        (EXAM_TYPE_CHECKUP, checkup_months),
    ):
        existing = db.scalar(select(ExamType).where(ExamType.name == name))
        if existing is None:
            existing = ExamType(name=name, periodicity_months=months)
            db.add(existing)
            db.flush()
            print(f"Создан вид осмотра «{name}» с периодичностью {months} мес.")
        else:
            print(f"Вид осмотра «{name}» уже существует, периодичность не изменялась")
        exam_types[name] = existing

    specialty_therapist, _ = _get_or_create(db, Specialty, name="Терапевт")
    specialty_cardio, _ = _get_or_create(db, Specialty, name="Кардиолог")
    cabinet_101, _ = _get_or_create(
        db, Cabinet, cabinet_number="101", defaults={"location": "1 этаж"}
    )
    cabinet_202, _ = _get_or_create(
        db, Cabinet, cabinet_number="202", defaults={"location": "2 этаж"}
    )

    services: dict[str, MedicalService] = {}
    for code, name, service_type, days in (
        ("LAB-001", "Общий анализ крови", service_type_analysis, 1),
        ("LAB-002", "Биохимический анализ крови", service_type_analysis, 2),
        ("PROC-001", "Электрокардиография", service_type_procedure, 1),
        ("PROC-002", "Флюорография", service_type_procedure, 2),
    ):
        service, _ = _get_or_create(
            db,
            MedicalService,
            service_code=code,
            defaults={
                "name": name,
                "service_type_id": service_type.id,
                "execution_days": days,
            },
        )
        services[code] = service

    def ensure_user(
        login: str,
        role: Role,
        surname: str,
        first_name: str,
        patronymic: str | None = None,
    ) -> User:
        user = db.scalar(select(User).where(User.login == login))
        if user is None:
            user = User(
                role_id=role.id,
                surname=surname,
                first_name=first_name,
                patronymic=patronymic,
                login=login,
                password_hash=hash_password(password),
                is_blocked=False,
            )
            db.add(user)
            db.flush()
            print(f"Создан пользователь «{login}»")
        else:
            print(f"Пользователь «{login}» уже существует")
        return user

    ensure_user("admin", role_admin, "Администратор", "Системный")
    ensure_user("registrar", role_registrar, "Иванова", "Ольга", "Викторовна")
    doctor_user_1 = ensure_user(
        "doctor_terapevt", role_medworker, "Смирнов", "Алексей", "Петрович"
    )
    doctor_user_2 = ensure_user(
        "doctor_kardio", role_medworker, "Кузнецова", "Мария", "Сергеевна"
    )

    def ensure_doctor(user: User, specialty: Specialty, cabinet: Cabinet) -> Doctor:
        doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if doctor is None:
            doctor = Doctor(
                user_id=user.id,
                specialty_id=specialty.id,
                cabinet_id=cabinet.id,
            )
            db.add(doctor)
            db.flush()
            print(f"Создан профиль врача для «{user.login}»")
        return doctor

    doctor_1 = ensure_doctor(doctor_user_1, specialty_therapist, cabinet_101)
    doctor_2 = ensure_doctor(doctor_user_2, specialty_cardio, cabinet_202)

    today = date.today()
    patients_data = [
        {
            "surname": "Иванов",
            "first_name": "Иван",
            "patronymic": "Иванович",
            "birth_date": date(1985, 3, 14),
            "sex": "мужской",
            "oms_policy": "2200000000000001",
            "snils": "123-456-789 01",
            "address": "г. Томск, ул. Ленина, д. 1, кв. 1",
            "phone": "+7-900-000-00-01",
            "email": "ivanov@example.com",
        },
        {
            "surname": "Петрова",
            "first_name": "Анна",
            "patronymic": "Сергеевна",
            "birth_date": date(1978, 7, 22),
            "sex": "женский",
            "oms_policy": "2200000000000002",
            "snils": "123-456-789 02",
            "address": "г. Томск, ул. Мира, д. 2, кв. 2",
            "phone": "+7-900-000-00-02",
            "email": "petrova@example.com",
        },
        {
            "surname": "Сидоров",
            "first_name": "Петр",
            "patronymic": "Алексеевич",
            "birth_date": date(1992, 11, 5),
            "sex": "мужской",
            "oms_policy": "2200000000000003",
            "snils": "123-456-789 03",
            "address": "г. Томск, ул. Савиных, д. 3, кв. 3",
            "phone": "+7-900-000-00-03",
            "email": "sidorov@example.com",
        },
    ]
    patients: dict[str, Patient] = {}
    created_patients: set[str] = set()
    for data in patients_data:
        existing = db.scalar(select(Patient).where(Patient.oms_policy == data["oms_policy"]))
        if existing is None:
            patient = Patient(**data)
            db.add(patient)
            db.flush()
            created_patients.add(data["surname"])
            print(f"Создан пациент «{data['surname']} {data['first_name']}»")
        else:
            patient = existing
            print(f"Пациент «{data['surname']} {data['first_name']}» уже существует")
        patients[data["surname"]] = patient

    if "Иванов" in created_patients:
        db.add(
            Exam(
                patient_id=patients["Иванов"].id,
                doctor_id=doctor_1.id,
                exam_type_id=exam_types[EXAM_TYPE_DISPENSARY].id,
                exam_status_id=status_planned.id,
                planned_date=today,
            )
        )
    if "Петрова" in created_patients:
        visit_date = today - timedelta(days=400)
        db.add(
            Exam(
                patient_id=patients["Петрова"].id,
                doctor_id=doctor_1.id,
                exam_type_id=exam_types[EXAM_TYPE_DISPENSARY].id,
                exam_status_id=status_completed.id,
                planned_date=visit_date,
                actual_date=visit_date,
                conclusion="Патологии не выявлено. Состояние удовлетворительное.",
                health_group="1",
                recommendations="Повторный осмотр в плановом порядке, здоровый образ жизни.",
            )
        )
        db.add(
            Assignment(
                patient_id=patients["Петрова"].id,
                doctor_id=doctor_1.id,
                service_id=services["LAB-001"].id,
                assignment_status_id=assignment_completed.id,
                assigned_date=visit_date,
            )
        )
    if "Сидоров" in created_patients:
        db.add(
            Exam(
                patient_id=patients["Сидоров"].id,
                doctor_id=doctor_2.id,
                exam_type_id=exam_types[EXAM_TYPE_CHECKUP].id,
                exam_status_id=status_planned.id,
                planned_date=today + timedelta(days=7),
            )
        )
        db.add(
            Assignment(
                patient_id=patients["Сидоров"].id,
                doctor_id=doctor_2.id,
                service_id=services["PROC-001"].id,
                assignment_status_id=assignment_assigned.id,
                assigned_date=today,
            )
        )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        _die("не удалось сохранить демонстрационные данные")
    print("Демонстрационные данные готовы. Пароль всех демо-пользователей задан при запуске.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="Служебные команды информационной системы учёта диспансеризации",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_admin_parser = subparsers.add_parser(
        "create-admin", help="Создать учётную запись администратора"
    )
    create_admin_parser.add_argument("--login", required=True, help="Логин администратора")
    create_admin_parser.add_argument("--surname", default="Администратор")
    create_admin_parser.add_argument("--first-name", default="Системный")
    create_admin_parser.add_argument("--patronymic", default=None)
    create_admin_parser.add_argument(
        "--password", default=None, help="Пароль (иначе ADMIN_PASSWORD или интерактивный ввод)"
    )

    demo_parser = subparsers.add_parser(
        "seed-demo", help="Заполнить базу демонстрационными данными"
    )
    demo_parser.add_argument(
        "--dispensary-months",
        type=int,
        required=True,
        help="Периодичность диспансеризации в месяцах",
    )
    demo_parser.add_argument(
        "--checkup-months",
        type=int,
        required=True,
        help="Периодичность профилактического осмотра в месяцах",
    )
    demo_parser.add_argument(
        "--password", default=None, help="Пароль демо-пользователей (иначе DEMO_PASSWORD)"
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    db = SessionLocal()
    try:
        if args.command == "create-admin":
            password = _resolve_password(args.password, "ADMIN_PASSWORD")
            user = create_admin(
                db,
                login=args.login,
                password=password,
                surname=args.surname,
                first_name=args.first_name,
                patronymic=args.patronymic,
            )
            print(f"Администратор «{user.login}» создан.")
        elif args.command == "seed-demo":
            password = _resolve_password(args.password, "DEMO_PASSWORD")
            seed_demo(
                db,
                dispensary_months=args.dispensary_months,
                checkup_months=args.checkup_months,
                password=password,
            )
    finally:
        db.close()


if __name__ == "__main__":
    main()
