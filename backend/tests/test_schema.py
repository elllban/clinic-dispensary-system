from sqlalchemy import inspect, text

from app.database import engine

EXPECTED_TABLES = {
    "roles",
    "specialties",
    "cabinets",
    "exam_types",
    "exam_statuses",
    "service_types",
    "assignment_statuses",
    "users",
    "doctors",
    "patients",
    "medical_services",
    "exams",
    "assignments",
}

# (data_type, character_maximum_length, is_nullable)
EXPECTED_COLUMNS: dict[str, dict[str, tuple[str, int | None, bool]]] = {
    "roles": {
        "id": ("integer", None, False),
        "role_name": ("character varying", 50, False),
    },
    "specialties": {
        "id": ("integer", None, False),
        "name": ("character varying", 120, False),
    },
    "cabinets": {
        "id": ("integer", None, False),
        "cabinet_number": ("character varying", 20, False),
        "location": ("character varying", 100, True),
    },
    "exam_types": {
        "id": ("integer", None, False),
        "name": ("character varying", 100, False),
        "periodicity_months": ("smallint", None, False),
    },
    "exam_statuses": {
        "id": ("integer", None, False),
        "name": ("character varying", 50, False),
    },
    "service_types": {
        "id": ("integer", None, False),
        "name": ("character varying", 50, False),
    },
    "assignment_statuses": {
        "id": ("integer", None, False),
        "name": ("character varying", 50, False),
    },
    "users": {
        "id": ("integer", None, False),
        "role_id": ("integer", None, False),
        "surname": ("character varying", 100, False),
        "first_name": ("character varying", 100, False),
        "patronymic": ("character varying", 100, True),
        "login": ("character varying", 64, False),
        "password_hash": ("character varying", 255, False),
        "is_blocked": ("boolean", None, False),
    },
    "doctors": {
        "id": ("integer", None, False),
        "user_id": ("integer", None, False),
        "specialty_id": ("integer", None, False),
        "cabinet_id": ("integer", None, False),
    },
    "patients": {
        "id": ("integer", None, False),
        "surname": ("character varying", 100, False),
        "first_name": ("character varying", 100, False),
        "patronymic": ("character varying", 100, True),
        "birth_date": ("date", None, False),
        "sex": ("character varying", 20, False),
        "oms_policy": ("character varying", 32, False),
        "snils": ("character varying", 14, True),
        "address": ("text", None, True),
        "phone": ("character varying", 20, True),
        "email": ("character varying", 254, True),
    },
    "medical_services": {
        "id": ("integer", None, False),
        "service_code": ("character varying", 30, False),
        "name": ("character varying", 150, True),
        "service_type_id": ("integer", None, False),
        "execution_days": ("smallint", None, False),
    },
    "exams": {
        "id": ("integer", None, False),
        "patient_id": ("integer", None, False),
        "doctor_id": ("integer", None, False),
        "exam_type_id": ("integer", None, False),
        "exam_status_id": ("integer", None, False),
        "planned_date": ("date", None, False),
        "actual_date": ("date", None, True),
        "conclusion": ("text", None, True),
        "health_group": ("character varying", 50, True),
        "recommendations": ("text", None, True),
    },
    "assignments": {
        "id": ("integer", None, False),
        "patient_id": ("integer", None, False),
        "doctor_id": ("integer", None, False),
        "service_id": ("integer", None, False),
        "assignment_status_id": ("integer", None, False),
        "assigned_date": ("date", None, True),
    },
}

EXPECTED_UNIQUES = {
    "roles": {("role_name",)},
    "specialties": {("name",)},
    "cabinets": set(),
    "exam_types": {("name",)},
    "exam_statuses": {("name",)},
    "service_types": {("name",)},
    "assignment_statuses": {("name",)},
    "users": {("login",)},
    "doctors": {("user_id",)},
    "patients": {("oms_policy",), ("snils",)},
    "medical_services": {("service_code",)},
    "exams": set(),
    "assignments": set(),
}

# (columns, referred_table, referred_columns, ondelete, constraint_name)
EXPECTED_FKS = {
    "users": [("role_id", "roles", "id", "RESTRICT", "fk_users_role")],
    "doctors": [
        ("user_id", "users", "id", "RESTRICT", "fk_doctors_user"),
        ("specialty_id", "specialties", "id", "RESTRICT", "fk_doctors_specialty"),
        ("cabinet_id", "cabinets", "id", "RESTRICT", "fk_doctors_cabinet"),
    ],
    "medical_services": [
        ("service_type_id", "service_types", "id", "RESTRICT", "fk_medical_services_type")
    ],
    "exams": [
        ("patient_id", "patients", "id", "RESTRICT", "fk_exams_patient"),
        ("doctor_id", "doctors", "id", "RESTRICT", "fk_exams_doctor"),
        ("exam_type_id", "exam_types", "id", "RESTRICT", "fk_exams_type"),
        ("exam_status_id", "exam_statuses", "id", "RESTRICT", "fk_exams_status"),
    ],
    "assignments": [
        ("patient_id", "patients", "id", "RESTRICT", "fk_assignments_patient"),
        ("doctor_id", "doctors", "id", "RESTRICT", "fk_assignments_doctor"),
        ("service_id", "medical_services", "id", "RESTRICT", "fk_assignments_service"),
        (
            "assignment_status_id",
            "assignment_statuses",
            "id",
            "RESTRICT",
            "fk_assignments_status",
        ),
    ],
}

EXPECTED_INDEXES = {
    "users": {"idx_users_role_id"},
    "doctors": {"idx_doctors_specialty_id", "idx_doctors_cabinet_id"},
    "medical_services": {"idx_medical_services_service_type_id"},
    "exams": {
        "idx_exams_patient_id",
        "idx_exams_doctor_planned_date",
        "idx_exams_exam_type_id",
        "idx_exams_exam_status_id",
    },
    "assignments": {
        "idx_assignments_patient_id",
        "idx_assignments_doctor_id",
        "idx_assignments_service_id",
        "idx_assignments_status_id",
        "idx_assignments_assigned_date",
    },
}


def test_all_tables_created():
    inspector = inspect(engine)
    assert set(inspector.get_table_names()) == EXPECTED_TABLES | {"alembic_version"}


def test_columns_types_lengths_nullability_and_identity():
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """
                SELECT table_name, column_name, data_type, character_maximum_length,
                       is_nullable, is_identity, identity_generation, column_default
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = ANY(:tables)
                """
            ),
            {"tables": list(EXPECTED_TABLES)},
        ).mappings()
        actual: dict[str, dict[str, dict]] = {}
        for row in rows:
            actual.setdefault(row["table_name"], {})[row["column_name"]] = dict(row)

    assert set(actual) == EXPECTED_TABLES
    for table, expected_columns in EXPECTED_COLUMNS.items():
        assert set(actual[table]) == set(expected_columns), table
        for column, (data_type, length, nullable) in expected_columns.items():
            info = actual[table][column]
            assert info["data_type"] == data_type, f"{table}.{column}"
            assert info["character_maximum_length"] == length, f"{table}.{column}"
            assert (info["is_nullable"] == "YES") is nullable, f"{table}.{column}"
            if column == "id":
                assert info["is_identity"] == "YES", f"{table}.id"
                assert info["identity_generation"] == "BY DEFAULT", f"{table}.id"
            else:
                assert info["is_identity"] == "NO", f"{table}.{column}"
                assert info["column_default"] is None, f"{table}.{column}"


def test_primary_keys():
    inspector = inspect(engine)
    for table in EXPECTED_TABLES:
        pk = inspector.get_pk_constraint(table)
        assert pk["constrained_columns"] == ["id"], table


def test_unique_constraints_match_schema_sql():
    inspector = inspect(engine)
    for table in EXPECTED_TABLES:
        actual = {
            tuple(constraint["column_names"])
            for constraint in inspector.get_unique_constraints(table)
        }
        assert actual == EXPECTED_UNIQUES[table], table


def test_foreign_keys_and_on_delete_restrict():
    inspector = inspect(engine)
    for table in EXPECTED_TABLES:
        actual = set()
        for fk in inspector.get_foreign_keys(table):
            actual.add(
                (
                    fk["constrained_columns"][0],
                    fk["referred_table"],
                    fk["referred_columns"][0],
                    (fk.get("options") or {}).get("ondelete"),
                    fk.get("name"),
                )
            )
        assert actual == set(EXPECTED_FKS.get(table, [])), table


def test_indexes_match_schema_sql():
    inspector = inspect(engine)
    for table in EXPECTED_TABLES:
        names = {
            index["name"]
            for index in inspector.get_indexes(table)
            if (index["name"] or "").startswith("idx_")
        }
        assert names == EXPECTED_INDEXES.get(table, set()), table


def test_reference_values_seeded_and_exam_types_not_invented():
    with engine.connect() as connection:
        roles = {
            row[0]
            for row in connection.execute(text("SELECT role_name FROM roles"))
        }
        exam_statuses = {
            row[0] for row in connection.execute(text("SELECT name FROM exam_statuses"))
        }
        service_types = {
            row[0] for row in connection.execute(text("SELECT name FROM service_types"))
        }
        assignment_statuses = {
            row[0]
            for row in connection.execute(text("SELECT name FROM assignment_statuses"))
        }
        exam_types_count = connection.execute(
            text("SELECT count(*) FROM exam_types")
        ).scalar_one()

    assert roles == {"администратор", "регистратор", "медработник"}
    assert exam_statuses == {"запланирован", "завершен", "неявка"}
    assert service_types == {"анализ", "процедура"}
    assert assignment_statuses == {"назначено", "выполнено"}
    assert exam_types_count == 0


def test_doctor_user_relationship_is_one_to_zero_or_one():
    inspector = inspect(engine)
    unique_columns = [
        tuple(c["column_names"]) for c in inspector.get_unique_constraints("doctors")
    ]
    assert ("user_id",) in unique_columns
