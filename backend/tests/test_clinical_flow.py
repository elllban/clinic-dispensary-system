from datetime import date, timedelta
from io import BytesIO

from conftest import create_doctor_direct, create_user_direct, login
from fastapi.testclient import TestClient
from pypdf import PdfReader


def patient_payload(**overrides):
    payload = {
        "surname": "Иванов",
        "first_name": "Иван",
        "patronymic": "Иванович",
        "birth_date": "1985-03-14",
        "sex": "мужской",
        "oms_policy": "2200000000000001",
        "snils": "123-456-789 01",
        "address": "г. Томск, ул. Ленина, д. 1",
        "phone": "+7-900-000-00-01",
        "email": "ivanov@example.com",
    }
    payload.update(overrides)
    return payload


def setup_staff(db, refs):
    registrar = create_user_direct(
        db,
        "регистратор",
        "reg",
        surname="Регистраторова",
        first_name="Ольга",
        patronymic="Викторовна",
    )
    doctor_user_1, doctor_1 = create_doctor_direct(db, refs, "doc1")
    doctor_user_2, doctor_2 = create_doctor_direct(
        db, refs, "doc2", specialty="Кардиолог", cabinet="202"
    )
    return registrar, doctor_user_1, doctor_1, doctor_user_2, doctor_2


def create_patient_via_api(client: TestClient, **overrides) -> dict:
    response = client.post("/api/patients", json=patient_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def test_patient_registration_search_update_and_validation(client: TestClient, db, refs):
    setup_staff(db, refs)
    assert login(client, "reg").status_code == 200

    patient = create_patient_via_api(client)
    assert patient["full_name"] == "Иванов Иван Иванович"
    assert patient["oms_policy"] == "2200000000000001"

    duplicate_oms = client.post("/api/patients", json=patient_payload())
    assert duplicate_oms.status_code == 409

    second = create_patient_via_api(
        client,
        surname="Петрова",
        first_name="Анна",
        patronymic=None,
        oms_policy="2200000000000002",
        snils=None,
    )
    third = create_patient_via_api(
        client,
        surname="Сидорова",
        first_name="Мария",
        patronymic=None,
        oms_policy="2200000000000003",
        snils=None,
    )
    assert second["snils"] is None and third["snils"] is None

    duplicate_snils = client.post(
        "/api/patients",
        json=patient_payload(oms_policy="2200000000000004"),
    )
    assert duplicate_snils.status_code == 409

    search_q = client.get("/api/patients", params={"q": "иван"})
    assert search_q.status_code == 200
    assert search_q.json()["total"] == 1
    found = search_q.json()["items"][0]
    assert found["phone"] == "+7-900-000-00-01"
    assert found["oms_policy"] == "2200000000000001"

    search_filters = client.get(
        "/api/patients",
        params={
            "surname": "иванов",
            "birth_date": "1985-03-14",
            "limit": 10,
        },
    )
    assert search_filters.status_code == 200
    assert search_filters.json()["total"] == 1

    updated = client.put(
        f"/api/patients/{patient['id']}",
        json=patient_payload(
            surname="Иванов-Обновлённый",
            phone="+7-900-000-00-99",
            snils=None,
            patronymic=None,
        ),
    )
    assert updated.status_code == 200
    assert updated.json()["surname"] == "Иванов-Обновлённый"
    assert updated.json()["full_name"] == "Иванов-Обновлённый Иван"
    assert updated.json()["phone"] == "+7-900-000-00-99"

    invalid_required = client.post(
        "/api/patients", json=patient_payload(oms_policy="2200000000000009", surname="")
    )
    assert invalid_required.status_code == 422
    assert "detail" in invalid_required.json()

    future_birth = client.post(
        "/api/patients",
        json=patient_payload(
            oms_policy="2200000000000005",
            birth_date=(date.today() + timedelta(days=1)).isoformat(),
        ),
    )
    assert future_birth.status_code == 422
    assert "Дата рождения" in future_birth.json()["detail"]

    bad_date = client.get("/api/patients", params={"birth_date": "not-a-date"})
    assert bad_date.status_code == 422

    assert client.get("/api/patients/99999").status_code == 404

    client.post("/api/auth/logout")
    assert login(client, "doc1").status_code == 200
    assert client.get("/api/patients").status_code == 200
    assert client.post("/api/patients", json=patient_payload()).status_code == 403
    assert (
        client.put(f"/api/patients/{patient['id']}", json=patient_payload()).status_code
        == 403
    )


def test_exam_schedule_completion_assignments_and_pdf(client: TestClient, db, refs):
    registrar, doctor_user_1, doctor_1, doctor_user_2, doctor_2 = setup_staff(db, refs)
    today = date.today()

    assert login(client, "reg").status_code == 200
    patient = create_patient_via_api(client)

    exam_response = client.post(
        "/api/exams",
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor_1.id,
            "exam_type_id": refs["exam_types"]["Диспансеризация"],
            "planned_date": today.isoformat(),
        },
    )
    assert exam_response.status_code == 201, exam_response.text
    exam = exam_response.json()
    assert exam["exam_status"]["name"] == "запланирован"
    assert exam["patient"]["full_name"] == "Иванов Иван Иванович"
    assert exam["doctor"]["full_name"] == "Врач doc1 Тестович"
    assert exam["exam_type"]["name"] == "Диспансеризация"
    assert exam["actual_date"] is None

    schedule = client.get(
        "/api/exams",
        params={"date_from": today.isoformat(), "date_to": today.isoformat()},
    )
    assert schedule.status_code == 200
    assert schedule.json()["total"] == 1

    rescheduled_date = (today + timedelta(days=1)).isoformat()
    rescheduled = client.put(
        f"/api/exams/{exam['id']}",
        json={
            "doctor_id": doctor_1.id,
            "exam_type_id": refs["exam_types"]["Профилактический осмотр"],
            "planned_date": rescheduled_date,
        },
    )
    assert rescheduled.status_code == 200
    assert rescheduled.json()["planned_date"] == rescheduled_date
    assert rescheduled.json()["exam_type"]["name"] == "Профилактический осмотр"

    no_show = client.post(f"/api/exams/{exam['id']}/no-show")
    assert no_show.status_code == 200
    assert no_show.json()["exam_status"]["name"] == "неявка"
    assert client.post(f"/api/exams/{exam['id']}/no-show").status_code == 409
    assert (
        client.put(
            f"/api/exams/{exam['id']}",
            json={
                "doctor_id": doctor_1.id,
                "exam_type_id": refs["exam_types"]["Диспансеризация"],
                "planned_date": today.isoformat(),
            },
        ).status_code
        == 409
    )

    second_exam_response = client.post(
        "/api/exams",
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor_1.id,
            "exam_type_id": refs["exam_types"]["Диспансеризация"],
            "planned_date": today.isoformat(),
        },
    )
    assert second_exam_response.status_code == 201
    second_exam = second_exam_response.json()

    other_doctor_exam_response = client.post(
        "/api/exams",
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor_2.id,
            "exam_type_id": refs["exam_types"]["Диспансеризация"],
            "planned_date": today.isoformat(),
        },
    )
    assert other_doctor_exam_response.status_code == 201
    other_doctor_exam = other_doctor_exam_response.json()

    unknown_patient = client.post(
        "/api/exams",
        json={
            "patient_id": 99999,
            "doctor_id": doctor_1.id,
            "exam_type_id": refs["exam_types"]["Диспансеризация"],
            "planned_date": today.isoformat(),
        },
    )
    assert unknown_patient.status_code == 404
    unknown_doctor = client.post(
        "/api/exams",
        json={
            "patient_id": patient["id"],
            "doctor_id": 99999,
            "exam_type_id": refs["exam_types"]["Диспансеризация"],
            "planned_date": today.isoformat(),
        },
    )
    assert unknown_doctor.status_code == 422

    assert client.post(
        f"/api/exams/{second_exam['id']}/complete",
        json={
            "actual_date": today.isoformat(),
            "conclusion": "Попытка закрыть регистратором",
        },
    ).status_code == 403

    client.post("/api/auth/logout")
    assert login(client, "doc1").status_code == 200

    own_exams = client.get("/api/exams")
    assert own_exams.status_code == 200
    own_ids = {item["id"] for item in own_exams.json()["items"]}
    assert own_ids == {exam["id"], second_exam["id"]}
    assert other_doctor_exam["id"] not in own_ids

    forced_other = client.get("/api/exams", params={"doctor_id": doctor_2.id})
    assert {item["id"] for item in forced_other.json()["items"]} == own_ids

    assert client.get(f"/api/exams/{other_doctor_exam['id']}").status_code == 403
    assert (
        client.post(
            f"/api/exams/{other_doctor_exam['id']}/complete",
            json={"actual_date": today.isoformat(), "conclusion": "Чужой осмотр"},
        ).status_code
        == 403
    )

    invalid_close = client.post(
        f"/api/exams/{second_exam['id']}/complete",
        json={"actual_date": today.isoformat(), "conclusion": "   "},
    )
    assert invalid_close.status_code == 422

    completed = client.post(
        f"/api/exams/{second_exam['id']}/complete",
        json={
            "actual_date": today.isoformat(),
            "conclusion": "Патологии не выявлено",
            "health_group": "1",
            "recommendations": "Повторный осмотр через год",
        },
    )
    assert completed.status_code == 200, completed.text
    completed_body = completed.json()
    assert completed_body["exam_status"]["name"] == "завершен"
    assert completed_body["actual_date"] == today.isoformat()
    assert completed_body["conclusion"] == "Патологии не выявлено"
    assert completed_body["health_group"] == "1"
    assert (
        client.post(
            f"/api/exams/{second_exam['id']}/complete",
            json={"actual_date": today.isoformat(), "conclusion": "Повторно"},
        ).status_code
        == 409
    )

    assignment_response = client.post(
        "/api/assignments",
        json={
            "patient_id": patient["id"],
            "service_id": refs["services"]["LAB-001"],
            "assigned_date": today.isoformat(),
        },
    )
    assert assignment_response.status_code == 201, assignment_response.text
    assignment = assignment_response.json()
    assert assignment["assignment_status"]["name"] == "назначено"
    assert assignment["service"]["service_code"] == "LAB-001"
    assert assignment["service"]["service_type"]["name"] == "анализ"
    assert assignment["doctor"]["id"] == doctor_1.id

    assignment_without_date = client.post(
        "/api/assignments",
        json={
            "patient_id": patient["id"],
            "service_id": refs["services"]["PROC-001"],
            "assigned_date": None,
            "assignment_status_id": refs["assignment_statuses"]["выполнено"],
        },
    )
    assert assignment_without_date.status_code == 201
    assert assignment_without_date.json()["assigned_date"] is None
    assert assignment_without_date.json()["assignment_status"]["name"] == "выполнено"

    unknown_service = client.post(
        "/api/assignments",
        json={"patient_id": patient["id"], "service_id": 99999},
    )
    assert unknown_service.status_code == 422

    updated_assignment = client.put(
        f"/api/assignments/{assignment['id']}",
        json={
            "service_id": refs["services"]["LAB-001"],
            "assignment_status_id": refs["assignment_statuses"]["выполнено"],
            "assigned_date": today.isoformat(),
        },
    )
    assert updated_assignment.status_code == 200
    assert updated_assignment.json()["assignment_status"]["name"] == "выполнено"

    history = client.get(f"/api/patients/{patient['id']}/history")
    assert history.status_code == 200
    history_body = history.json()
    assert len(history_body["exams"]) == 3
    assert len(history_body["assignments"]) == 2
    assert history_body["patient"]["full_name"] == "Иванов Иван Иванович"

    pdf_response = client.get(f"/api/patients/{patient['id']}/summary.pdf")
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"].startswith("application/pdf")
    assert pdf_response.headers["cache-control"] == "no-store"
    assert pdf_response.content.startswith(b"%PDF")
    reader = PdfReader(BytesIO(pdf_response.content))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Иванов" in pdf_text
    assert "Патологии не выявлено" in pdf_text
    assert "Общий анализ крови" in pdf_text
    assert "Электрокардиография" in pdf_text
    assert client.get("/api/patients/99999/summary.pdf").status_code == 404

    client.post("/api/auth/logout")
    assert login(client, "doc2").status_code == 200
    assert (
        client.put(
            f"/api/assignments/{assignment['id']}",
            json={
                "service_id": refs["services"]["LAB-001"],
                "assignment_status_id": refs["assignment_statuses"]["назначено"],
                "assigned_date": today.isoformat(),
            },
        ).status_code
        == 403
    )
    assert client.get(f"/api/patients/{patient['id']}/history").status_code == 200

    client.post("/api/auth/logout")
    assert login(client, "reg").status_code == 200
    assert client.get(f"/api/patients/{patient['id']}/summary.pdf").status_code == 403
    assert client.post(
        "/api/assignments",
        json={"patient_id": patient["id"], "service_id": refs["services"]["LAB-001"]},
    ).status_code == 403
    assert client.post(
        f"/api/exams/{other_doctor_exam['id']}/complete",
        json={"actual_date": today.isoformat(), "conclusion": "Нельзя"},
    ).status_code == 403
    registrar_exams = client.get("/api/exams")
    assert registrar_exams.status_code == 200
    assert registrar_exams.json()["total"] == 3
    assert client.get("/api/assignments").status_code == 200


def test_medworker_without_doctor_profile_is_denied_clinical_access(
    client: TestClient, db, refs
):
    create_user_direct(db, "регистратор", "reg")
    assert login(client, "reg").status_code == 200
    patient = create_patient_via_api(client)
    client.post("/api/auth/logout")

    create_user_direct(db, "медработник", "med_no_profile", is_blocked=False)
    assert login(client, "med_no_profile").status_code == 200
    assert client.get("/api/doctors").status_code == 200

    for path in (
        "/api/patients",
        f"/api/patients/{patient['id']}",
        f"/api/patients/{patient['id']}/history",
        f"/api/patients/{patient['id']}/summary.pdf",
        "/api/exams",
        "/api/assignments",
    ):
        response = client.get(path)
        assert response.status_code == 403, path
        assert "Профиль врача" in response.json()["detail"]

    response = client.post(
        "/api/assignments",
        json={"patient_id": patient["id"], "service_id": refs["services"]["LAB-001"]},
    )
    assert response.status_code == 403
