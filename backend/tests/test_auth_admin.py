from conftest import create_user_direct, login
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import User
from app.security import verify_password


def test_login_me_logout(client: TestClient, db):
    admin = create_user_direct(
        db,
        "администратор",
        "admin",
        surname="Администраторов",
        first_name="Иван",
        patronymic=None,
    )

    bad = login(client, "admin", "wrong-password")
    assert bad.status_code == 401

    response = login(client, "admin")
    assert response.status_code == 200
    body = response.json()
    assert body["login"] == "admin"
    assert body["full_name"] == "Администраторов Иван"
    assert body["role"]["role_name"] == "администратор"
    assert "HttpOnly" in response.headers.get("set-cookie", "")

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == admin.id

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_unauthenticated_requests_are_rejected(client: TestClient, refs):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/patients").status_code == 401
    assert client.get("/api/doctors").status_code == 401
    assert client.get("/api/reports/exams").status_code == 401
    assert client.get("/api/reports/exams/pdf").status_code == 401


def test_blocked_user_cannot_login_and_session_is_invalidated(client: TestClient, db):
    create_user_direct(db, "регистратор", "registrar")
    assert login(client, "registrar").status_code == 200
    assert client.get("/api/auth/me").status_code == 200

    user = db.scalar(select(User).where(User.login == "registrar"))
    user.is_blocked = True
    db.commit()

    assert client.get("/api/auth/me").status_code == 401
    assert login(client, "registrar").status_code == 401


def test_admin_management_and_role_restrictions(client: TestClient, db, refs):
    create_user_direct(db, "администратор", "admin")
    assert login(client, "admin").status_code == 200

    roles = client.get("/api/directories/roles")
    assert roles.status_code == 200
    assert {role["role_name"] for role in roles.json()} == {
        "администратор",
        "регистратор",
        "медработник",
    }

    registrar_payload = {
        "role_id": refs["roles"]["регистратор"],
        "surname": "Регистраторова",
        "first_name": "Ольга",
        "patronymic": "Викторовна",
        "login": "reg1",
        "password": "password123",
        "is_blocked": False,
    }
    created_registrar = client.post("/api/admin/users", json=registrar_payload)
    assert created_registrar.status_code == 201
    registrar = created_registrar.json()
    assert registrar["role"]["role_name"] == "регистратор"

    duplicate_login = client.post("/api/admin/users", json=registrar_payload)
    assert duplicate_login.status_code == 409

    medworker_payload = {
        "role_id": refs["roles"]["медработник"],
        "surname": "Смирнов",
        "first_name": "Алексей",
        "patronymic": "Петрович",
        "login": "doc1",
        "password": "password123",
        "is_blocked": False,
    }
    created_medworker = client.post("/api/admin/users", json=medworker_payload)
    assert created_medworker.status_code == 201
    medworker = created_medworker.json()
    assert medworker["role"]["role_name"] == "медработник"
    assert verify_password(
        "password123",
        db.scalar(select(User).where(User.login == "doc1")).password_hash,
    )

    doctor_response = client.post(
        "/api/admin/doctors",
        json={
            "user_id": medworker["id"],
            "specialty_id": refs["specialties"]["Терапевт"],
            "cabinet_id": refs["cabinets"]["101"],
        },
    )
    assert doctor_response.status_code == 201
    doctor = doctor_response.json()
    assert doctor["full_name"] == "Смирнов Алексей Петрович"
    assert doctor["specialty"]["name"] == "Терапевт"
    assert doctor["cabinet"]["cabinet_number"] == "101"

    duplicate_doctor = client.post(
        "/api/admin/doctors",
        json={
            "user_id": medworker["id"],
            "specialty_id": refs["specialties"]["Кардиолог"],
            "cabinet_id": refs["cabinets"]["202"],
        },
    )
    assert duplicate_doctor.status_code == 409

    wrong_role_doctor = client.post(
        "/api/admin/doctors",
        json={
            "user_id": registrar["id"],
            "specialty_id": refs["specialties"]["Терапевт"],
            "cabinet_id": refs["cabinets"]["101"],
        },
    )
    assert wrong_role_doctor.status_code == 422

    change_role_to_registrar = client.put(
        f"/api/admin/users/{medworker['id']}",
        json={
            "role_id": refs["roles"]["регистратор"],
            "surname": "Смирнов",
            "first_name": "Алексей",
            "patronymic": "Петрович",
            "login": "doc1",
            "password": None,
            "is_blocked": False,
        },
    )
    assert change_role_to_registrar.status_code == 409

    create_specialty = client.post(
        "/api/directories/specialties", json={"name": "Хирург"}
    )
    assert create_specialty.status_code == 201
    duplicate_specialty = client.post(
        "/api/directories/specialties", json={"name": "Хирург"}
    )
    assert duplicate_specialty.status_code == 409

    create_cabinet = client.post(
        "/api/directories/cabinets",
        json={"cabinet_number": "303", "location": "3 этаж"},
    )
    assert create_cabinet.status_code == 201
    cabinet_id = create_cabinet.json()["id"]
    update_cabinet = client.put(
        f"/api/directories/cabinets/{cabinet_id}",
        json={"cabinet_number": "303А", "location": "3 этаж"},
    )
    assert update_cabinet.status_code == 200
    assert update_cabinet.json()["cabinet_number"] == "303А"
    assert client.delete(f"/api/directories/cabinets/{cabinet_id}").status_code == 200

    referenced_delete = client.delete(
        f"/api/directories/specialties/{refs['specialties']['Терапевт']}"
    )
    assert referenced_delete.status_code == 409

    create_exam_type = client.post(
        "/api/directories/exam-types",
        json={"name": "Углублённый осмотр", "periodicity_months": 6},
    )
    assert create_exam_type.status_code == 201
    assert create_exam_type.json()["periodicity_months"] == 6

    create_service = client.post(
        "/api/directories/medical-services",
        json={
            "service_code": "LAB-777",
            "name": "Новый анализ",
            "service_type_id": refs["service_types"]["анализ"],
            "execution_days": 3,
        },
    )
    assert create_service.status_code == 201
    assert create_service.json()["service_type"]["name"] == "анализ"

    block_registrar = client.put(
        f"/api/admin/users/{registrar['id']}",
        json={
            "role_id": refs["roles"]["регистратор"],
            "surname": "Регистраторова",
            "first_name": "Ольга",
            "patronymic": "Викторовна",
            "login": "reg1",
            "password": None,
            "is_blocked": True,
        },
    )
    assert block_registrar.status_code == 200
    assert block_registrar.json()["is_blocked"] is True

    admin_id = db.scalar(select(User.id).where(User.login == "admin"))
    block_self = client.put(
        f"/api/admin/users/{admin_id}",
        json={
            "role_id": refs["roles"]["администратор"],
            "surname": "Тестов",
            "first_name": "Тест",
            "patronymic": "Тестович",
            "login": "admin",
            "password": None,
            "is_blocked": True,
        },
    )
    assert block_self.status_code == 409

    assert client.get("/api/patients").status_code == 403

    client.post("/api/auth/logout")
    assert login(client, "reg1").status_code == 401
    assert login(client, "doc1").status_code == 200
    forbidden = client.post(
        "/api/directories/specialties", json={"name": "Запрещённая"}
    )
    assert forbidden.status_code == 403
    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/patients").status_code == 200


def test_update_user_password_and_read_list(client: TestClient, db, refs):
    create_user_direct(db, "администратор", "admin")
    user = create_user_direct(db, "регистратор", "reg2")
    assert login(client, "admin").status_code == 200

    page = client.get("/api/admin/users", params={"q": "reg2"})
    assert page.status_code == 200
    assert page.json()["total"] == 1

    response = client.put(
        f"/api/admin/users/{user.id}",
        json={
            "role_id": refs["roles"]["регистратор"],
            "surname": "Новая",
            "first_name": "Фамилия",
            "patronymic": None,
            "login": "reg2",
            "password": "newpassword123",
            "is_blocked": False,
        },
    )
    assert response.status_code == 200
    assert response.json()["patronymic"] is None
    client.post("/api/auth/logout")
    assert login(client, "reg2", "password123").status_code == 401
    assert login(client, "reg2", "newpassword123").status_code == 200
