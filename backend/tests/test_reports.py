from datetime import date
from io import BytesIO

from conftest import create_doctor_direct, create_user_direct, login
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.models import Assignment, Exam, Patient
from app.routers.reports import add_months


def extract_pdf_text(response) -> str:
    reader = PdfReader(BytesIO(response.content))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def make_patient(db, number: int, surname: str) -> Patient:
    patient = Patient(
        surname=surname,
        first_name="Пациент",
        patronymic="Тестович",
        birth_date=date(1990, 1, 15),
        sex="мужской",
        oms_policy=f"oms-report-{number:04d}",
        snils=None,
        address=None,
        phone=None,
        email=None,
    )
    db.add(patient)
    db.flush()
    return patient


def make_exam(
    db,
    refs,
    patient: Patient,
    doctor_id: int,
    status_name: str,
    planned_date: date,
    exam_type_name: str = "Диспансеризация",
    actual_date: date | None = None,
) -> Exam:
    exam = Exam(
        patient_id=patient.id,
        doctor_id=doctor_id,
        exam_type_id=refs["exam_types"][exam_type_name],
        exam_status_id=refs["exam_statuses"][status_name],
        planned_date=planned_date,
        actual_date=actual_date,
    )
    db.add(exam)
    db.flush()
    return exam


def test_add_months_handles_month_end():
    assert add_months(date(2025, 1, 31), 1) == date(2025, 2, 28)
    assert add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)
    assert add_months(date(2025, 12, 15), 12) == date(2026, 12, 15)


def test_due_dispensary_report(client: TestClient, db, refs):
    create_user_direct(db, "регистратор", "reg")
    create_user_direct(db, "администратор", "admin")
    _, doctor = create_doctor_direct(db, refs, "doc1")

    make_patient(db, 1, "Никогда")
    due = make_patient(db, 2, "Вовремя")
    overdue = make_patient(db, 3, "Просрочен")
    not_due = make_patient(db, 4, "НеПора")
    no_show_only = make_patient(db, 5, "Неявка")

    make_exam(
        db, refs, due, doctor.id, "завершен", date(2025, 6, 15), actual_date=date(2025, 6, 15)
    )
    make_exam(
        db,
        refs,
        due,
        doctor.id,
        "запланирован",
        date(2026, 5, 1),
    )
    make_exam(
        db,
        refs,
        overdue,
        doctor.id,
        "завершен",
        date(2024, 12, 1),
        actual_date=date(2024, 12, 1),
    )
    make_exam(
        db,
        refs,
        not_due,
        doctor.id,
        "завершен",
        date(2026, 6, 1),
        actual_date=date(2026, 6, 1),
    )
    make_exam(db, refs, no_show_only, doctor.id, "неявка", date(2026, 2, 1))
    db.commit()

    assert login(client, "reg").status_code == 200
    response = client.get(
        "/api/reports/due-dispensary",
        params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["exam_type"]["name"] == "Диспансеризация"
    assert body["total"] == 4
    by_surname = {item["patient"]["surname"]: item for item in body["items"]}
    assert set(by_surname) == {"Никогда", "Вовремя", "Просрочен", "Неявка"}

    assert by_surname["Никогда"]["status"] == "never"
    assert by_surname["Никогда"]["last_exam_date"] is None
    assert by_surname["Никогда"]["next_due_date"] is None

    assert by_surname["Вовремя"]["status"] == "due"
    assert by_surname["Вовремя"]["last_exam_date"] == "2025-06-15"
    assert by_surname["Вовремя"]["next_due_date"] == "2026-06-15"
    assert by_surname["Вовремя"]["planned_exam_date"] == "2026-05-01"
    assert by_surname["Вовремя"]["planned_doctor_name"] == "Врач doc1 Тестович"

    assert by_surname["Просрочен"]["status"] == "overdue"
    assert by_surname["Просрочен"]["next_due_date"] == "2025-12-01"

    assert by_surname["Неявка"]["status"] == "never"

    filtered = client.get(
        "/api/reports/due-dispensary",
        params={
            "date_from": "2026-01-01",
            "date_to": "2026-12-31",
            "exam_type_id": refs["exam_types"]["Профилактический осмотр"],
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 5

    bad_period = client.get(
        "/api/reports/due-dispensary",
        params={"date_from": "2026-12-31", "date_to": "2026-01-01"},
    )
    assert bad_period.status_code == 422

    pdf_response = client.get(
        "/api/reports/due-dispensary/pdf",
        params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
    )
    assert pdf_response.status_code == 200, pdf_response.text
    assert pdf_response.headers["content-type"].startswith("application/pdf")
    assert pdf_response.headers["cache-control"] == "no-store"
    assert (
        'filename="due_dispensary_report_2026-01-01_2026-12-31.pdf"'
        in pdf_response.headers["content-disposition"]
    )
    assert pdf_response.content.startswith(b"%PDF")
    pdf_text = extract_pdf_text(pdf_response)
    assert "пациенты, подлежащие диспансеризации" in pdf_text.lower()
    assert "Диспансеризация" in pdf_text
    assert "01.01.2026 — 31.12.2026" in pdf_text
    assert "Никогда" in pdf_text
    assert "Вовремя" in pdf_text
    assert "Просрочено" in pdf_text
    assert "Врач doc1 Тестович" in pdf_text
    assert "НеПора" not in pdf_text

    bad_period_pdf = client.get(
        "/api/reports/due-dispensary/pdf",
        params={"date_from": "2026-12-31", "date_to": "2026-01-01"},
    )
    assert bad_period_pdf.status_code == 422

    client.post("/api/auth/logout")
    assert login(client, "admin").status_code == 200
    assert (
        client.get(
            "/api/reports/due-dispensary",
            params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/reports/due-dispensary/pdf",
            params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
        ).status_code
        == 403
    )


def test_exams_report_summary_and_pagination(client: TestClient, db, refs):
    create_user_direct(db, "регистратор", "reg")
    _, doctor = create_doctor_direct(db, refs, "doc1")

    patient = make_patient(db, 10, "Отчётный")
    make_exam(db, refs, patient, doctor.id, "запланирован", date(2026, 2, 10))
    make_exam(
        db, refs, patient, doctor.id, "завершен", date(2026, 2, 11), actual_date=date(2026, 2, 11)
    )
    make_exam(db, refs, patient, doctor.id, "неявка", date(2026, 2, 12))
    make_exam(db, refs, patient, doctor.id, "запланирован", date(2025, 12, 31))
    db.commit()

    assert login(client, "reg").status_code == 200
    response = client.get(
        "/api/reports/exams",
        params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 3
    assert body["summary"] == {
        "total": 3,
        "completed": 1,
        "unfinished": 2,
        "planned": 1,
        "no_show": 1,
    }
    assert [item["planned_date"] for item in body["items"]] == [
        "2026-02-10",
        "2026-02-11",
        "2026-02-12",
    ]

    filtered = client.get(
        "/api/reports/exams",
        params={
            "date_from": "2026-01-01",
            "date_to": "2026-12-31",
            "exam_type_id": refs["exam_types"]["Профилактический осмотр"],
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 0

    paginated = client.get(
        "/api/reports/exams",
        params={"date_from": "2026-01-01", "date_to": "2026-12-31", "limit": 1},
    )
    assert paginated.status_code == 200
    assert paginated.json()["total"] == 3
    assert len(paginated.json()["items"]) == 1

    pdf_response = client.get(
        "/api/reports/exams/pdf",
        params={
            "date_from": "2026-01-01",
            "date_to": "2026-12-31",
            "doctor_id": doctor.id,
        },
    )
    assert pdf_response.status_code == 200, pdf_response.text
    assert pdf_response.headers["content-type"].startswith("application/pdf")
    assert pdf_response.headers["cache-control"] == "no-store"
    assert (
        'filename="exams_report_2026-01-01_2026-12-31.pdf"'
        in pdf_response.headers["content-disposition"]
    )
    assert pdf_response.content.startswith(b"%PDF")
    pdf_text = extract_pdf_text(pdf_response)
    assert "Отчёт по осмотрам за период" in pdf_text
    assert "01.01.2026 — 31.12.2026" in pdf_text
    assert "Врач: Врач doc1 Тестович" in pdf_text
    assert "Всего осмотров: 3; завершено: 1; не завершено: 2" in pdf_text
    assert "неявок: 1" in pdf_text
    assert "Отчётный" in pdf_text
    assert "Диспансеризация" in pdf_text
    assert "запланирован" in pdf_text
    assert "завершен" in pdf_text
    assert "неявка" in pdf_text


def test_assignments_report_status_counts_and_undated(client: TestClient, db, refs):
    create_user_direct(db, "регистратор", "reg")
    _, doctor = create_doctor_direct(db, refs, "doc1")
    patient = make_patient(db, 20, "Назначенный")

    def add_assignment(service_code: str, status_name: str, assigned_date: date | None):
        assignment = Assignment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            service_id=refs["services"][service_code],
            assignment_status_id=refs["assignment_statuses"][status_name],
            assigned_date=assigned_date,
        )
        db.add(assignment)
        db.flush()

    add_assignment("LAB-001", "назначено", date(2026, 3, 10))
    add_assignment("PROC-001", "выполнено", date(2026, 4, 15))
    add_assignment("PROC-001", "назначено", None)
    add_assignment("LAB-001", "назначено", date(2025, 12, 31))
    db.commit()

    assert login(client, "reg").status_code == 200
    response = client.get(
        "/api/reports/assignments",
        params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 2
    assert body["summary"]["total"] == 2
    assert body["summary"]["undated_count"] == 1
    assert {
        item["status_name"]: item["count"] for item in body["summary"]["by_status"]
    } == {"назначено": 1, "выполнено": 1}
    assert [item["assigned_date"] for item in body["items"]] == [
        "2026-04-15",
        "2026-03-10",
    ]

    filtered = client.get(
        "/api/reports/assignments",
        params={
            "date_from": "2026-01-01",
            "date_to": "2026-12-31",
            "service_type_id": refs["service_types"]["процедура"],
        },
    )
    assert filtered.status_code == 200
    filtered_body = filtered.json()
    assert filtered_body["total"] == 1
    assert filtered_body["summary"]["undated_count"] == 1
    assert filtered_body["items"][0]["service"]["service_code"] == "PROC-001"
    assert {
        item["status_name"]: item["count"] for item in filtered_body["summary"]["by_status"]
    } == {"выполнено": 1}

    pdf_response = client.get(
        "/api/reports/assignments/pdf",
        params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
    )
    assert pdf_response.status_code == 200, pdf_response.text
    assert pdf_response.headers["content-type"].startswith("application/pdf")
    assert pdf_response.headers["cache-control"] == "no-store"
    assert (
        'filename="assignments_report_2026-01-01_2026-12-31.pdf"'
        in pdf_response.headers["content-disposition"]
    )
    assert pdf_response.content.startswith(b"%PDF")
    pdf_text = extract_pdf_text(pdf_response)
    assert "Отчёт по назначениям за период" in pdf_text
    assert "Назначений за период: 2" in pdf_text
    assert "Назначений без даты вне выбранного периода: 1" in pdf_text
    assert "Общий анализ крови" in pdf_text
    assert "Электрокардиография" in pdf_text
    assert "назначено" in pdf_text
    assert "выполнено" in pdf_text

    filtered_pdf = client.get(
        "/api/reports/assignments/pdf",
        params={
            "date_from": "2026-01-01",
            "date_to": "2026-12-31",
            "service_type_id": refs["service_types"]["процедура"],
        },
    )
    assert filtered_pdf.status_code == 200
    filtered_pdf_text = extract_pdf_text(filtered_pdf)
    assert "Тип услуги: процедура" in filtered_pdf_text
    assert "Назначений за период: 1" in filtered_pdf_text
    assert "Назначений без даты вне выбранного периода: 1" in filtered_pdf_text
    assert "Электрокардиография" in filtered_pdf_text
    assert "Общий анализ крови" not in filtered_pdf_text
