import os
from datetime import date, datetime
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import Assignment, Exam, Patient
from app.schemas import AssignmentReport, DueDispensaryReport, ExamReport

FONT_NAME = "ClinicSans"
FONT_BOLD = "ClinicSans-Bold"
PAGE_WIDTH, PAGE_HEIGHT = A4
LEFT_MARGIN = 15 * mm
RIGHT_MARGIN = 15 * mm
CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
REPORT_PAGE_WIDTH, REPORT_PAGE_HEIGHT = landscape(A4)
REPORT_MARGIN = 12 * mm
REPORT_CONTENT_WIDTH = REPORT_PAGE_WIDTH - 2 * REPORT_MARGIN


@lru_cache
def _register_fonts() -> None:
    regular_candidates = [
        os.getenv("PDF_FONT_PATH", ""),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/DejaVuSans.ttf",
    ]
    bold_candidates = [
        os.getenv("PDF_FONT_BOLD_PATH", ""),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/DejaVuSans-Bold.ttf",
    ]
    regular = next((p for p in regular_candidates if p and Path(p).is_file()), None)
    if regular is None:
        raise RuntimeError(
            "Не найден шрифт с поддержкой кириллицы для формирования PDF. "
            "Установите fonts-dejavu-core или задайте PDF_FONT_PATH."
        )
    bold = next((p for p in bold_candidates if p and Path(p).is_file()), regular)
    pdfmetrics.registerFont(TTFont(FONT_NAME, regular))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, bold))
    pdfmetrics.registerFontFamily(
        FONT_NAME,
        normal=FONT_NAME,
        bold=FONT_BOLD,
        italic=FONT_NAME,
        boldItalic=FONT_BOLD,
    )


def _styles() -> dict[str, ParagraphStyle]:
    return {
        "title": ParagraphStyle(
            "ClinicTitle",
            fontName=FONT_BOLD,
            fontSize=16,
            leading=20,
            alignment=1,
            textColor=colors.HexColor("#163a4a"),
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "ClinicSubtitle",
            fontName=FONT_NAME,
            fontSize=9,
            leading=12,
            alignment=1,
            textColor=colors.HexColor("#5a6b78"),
            spaceAfter=12,
        ),
        "section": ParagraphStyle(
            "ClinicSection",
            fontName=FONT_BOLD,
            fontSize=12,
            leading=15,
            textColor=colors.HexColor("#163a4a"),
            spaceBefore=10,
            spaceAfter=6,
        ),
        "exam_title": ParagraphStyle(
            "ClinicExamTitle",
            fontName=FONT_NAME,
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#163a4a"),
            spaceBefore=6,
            spaceAfter=4,
        ),
        "cell": ParagraphStyle(
            "ClinicCell",
            fontName=FONT_NAME,
            fontSize=8.5,
            leading=11.5,
        ),
        "cell_label": ParagraphStyle(
            "ClinicCellLabel",
            fontName=FONT_BOLD,
            fontSize=8.5,
            leading=11.5,
            textColor=colors.HexColor("#334854"),
        ),
        "header": ParagraphStyle(
            "ClinicHeader",
            fontName=FONT_BOLD,
            fontSize=8.5,
            leading=11.5,
            textColor=colors.white,
        ),
        "empty": ParagraphStyle(
            "ClinicEmpty",
            fontName=FONT_NAME,
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#5a6b78"),
        ),
        "meta": ParagraphStyle(
            "ClinicMeta",
            fontName=FONT_NAME,
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor("#334854"),
            spaceAfter=1,
        ),
        "report_cell": ParagraphStyle(
            "ClinicReportCell",
            fontName=FONT_NAME,
            fontSize=7.8,
            leading=10,
        ),
        "report_header": ParagraphStyle(
            "ClinicReportHeader",
            fontName=FONT_BOLD,
            fontSize=7.8,
            leading=10,
            textColor=colors.white,
        ),
    }


def _escape(value: object) -> str:
    return escape(str(value)).replace("\n", "<br/>")


def _value(value: object) -> str:
    if value is None or value == "":
        return "—"
    return _escape(value)


def _full_name(surname: str, first_name: str, patronymic: str | None) -> str:
    return " ".join(part for part in (surname, first_name, patronymic) if part)


def _format_date(value: date | None) -> str:
    return value.strftime("%d.%m.%Y") if value else "—"


def _info_table(rows: list[tuple[str, str]], styles: dict[str, ParagraphStyle]) -> Table:
    data = [
        [
            Paragraph(_escape(label), styles["cell_label"]),
            Paragraph(value, styles["cell"]),
        ]
        for label, value in rows
    ]
    table = Table(data, colWidths=[43 * mm, CONTENT_WIDTH - 43 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d6dee6")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f6f9")),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _doctor_line(exam: Exam) -> str:
    doctor = exam.doctor
    cabinet = doctor.cabinet
    cabinet_text = cabinet.cabinet_number
    if cabinet.location:
        cabinet_text += f" ({cabinet.location})"
    return (
        f"{_full_name(doctor.user.surname, doctor.user.first_name, doctor.user.patronymic)}, "
        f"{doctor.specialty.name}, каб. {cabinet_text}"
    )


def build_patient_summary_pdf(
    patient: Patient,
    exams: list[Exam],
    assignments: list[Assignment],
) -> bytes:
    _register_fonts()
    styles = _styles()
    buffer = BytesIO()
    generated_at = datetime.now().astimezone().strftime("%d.%m.%Y %H:%M")

    def draw_footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont(FONT_NAME, 8)
        canvas.setFillColor(colors.HexColor("#6b7b86"))
        canvas.drawString(LEFT_MARGIN, 10 * mm, f"Сформировано: {generated_at}")
        canvas.drawRightString(PAGE_WIDTH - RIGHT_MARGIN, 10 * mm, f"Страница {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=15 * mm,
        bottomMargin=18 * mm,
        title="Выписка по пациенту",
        author="Информационная система учёта диспансеризации и профилактических осмотров",
    )

    story = [
        Paragraph("ВЫПИСКА ПО ПАЦИЕНТУ", styles["title"]),
        Paragraph(
            "Информационная система учёта диспансеризации и профилактических осмотров",
            styles["subtitle"],
        ),
        Paragraph("Данные пациента", styles["section"]),
        _info_table(
            [
                (
                    "ФИО",
                    _value(
                        _full_name(patient.surname, patient.first_name, patient.patronymic)
                    ),
                ),
                ("Дата рождения", _format_date(patient.birth_date)),
                ("Пол", _value(patient.sex)),
                ("Полис ОМС", _value(patient.oms_policy)),
                ("СНИЛС", _value(patient.snils)),
                ("Адрес", _value(patient.address)),
                ("Телефон", _value(patient.phone)),
                ("Email", _value(patient.email)),
            ],
            styles,
        ),
        Paragraph("Результаты осмотров", styles["section"]),
    ]

    if not exams:
        story.append(Paragraph("Осмотры отсутствуют.", styles["empty"]))
    else:
        for exam in exams:
            title = f"{exam.exam_type.name} — {exam.exam_status.name}"
            story.append(Paragraph(f"<b>{_escape(title)}</b>", styles["exam_title"]))
            story.append(
                _info_table(
                    [
                        ("Плановая дата", _format_date(exam.planned_date)),
                        ("Фактическая дата", _format_date(exam.actual_date)),
                        ("Врач", _value(_doctor_line(exam))),
                        ("Статус", _value(exam.exam_status.name)),
                        ("Заключение", _value(exam.conclusion)),
                        ("Группа здоровья", _value(exam.health_group)),
                        ("Рекомендации", _value(exam.recommendations)),
                    ],
                    styles,
                )
            )

    story.append(Paragraph("Назначения анализов и процедур", styles["section"]))
    if not assignments:
        story.append(Paragraph("Назначения отсутствуют.", styles["empty"]))
    else:
        header = [
            Paragraph("Дата", styles["header"]),
            Paragraph("Услуга", styles["header"]),
            Paragraph("Врач", styles["header"]),
            Paragraph("Срок, дней", styles["header"]),
            Paragraph("Статус", styles["header"]),
        ]
        rows = [header]
        for assignment in assignments:
            service = assignment.service
            service_text = service.service_code
            if service.name:
                service_text += f" — {service.name}"
            service_text += f" ({service.service_type.name})"
            doctor = assignment.doctor
            rows.append(
                [
                    Paragraph(_format_date(assignment.assigned_date), styles["cell"]),
                    Paragraph(_escape(service_text), styles["cell"]),
                    Paragraph(
                        _escape(
                            _full_name(
                                doctor.user.surname,
                                doctor.user.first_name,
                                doctor.user.patronymic,
                            )
                        ),
                        styles["cell"],
                    ),
                    Paragraph(str(service.execution_days), styles["cell"]),
                    Paragraph(_escape(assignment.assignment_status.name), styles["cell"]),
                ]
            )
        table = Table(
            rows,
            colWidths=[22 * mm, 67 * mm, 43 * mm, 19 * mm, 29 * mm],
            repeatRows=1,
            hAlign="LEFT",
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b6470")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d6dee6")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f9fb")]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(table)

    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            "Выписка сформирована автоматически на основании данных информационной системы.",
            styles["empty"],
        )
    )

    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return buffer.getvalue()


def _report_table(
    columns: list[tuple[str, float]],
    rows: list[list[object]],
    styles: dict[str, ParagraphStyle],
) -> Table:
    total_weight = sum(weight for _, weight in columns)
    col_widths = [REPORT_CONTENT_WIDTH * weight / total_weight for _, weight in columns]
    data = [
        [Paragraph(_escape(title), styles["report_header"]) for title, _ in columns]
    ]
    for row in rows:
        data.append(
            [Paragraph(_value(cell), styles["report_cell"]) for cell in row]
        )
    table = Table(data, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b6470")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d6dee6")),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f6f9fb")],
                ),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _build_report_pdf(
    *,
    title: str,
    metadata: list[str],
    columns: list[tuple[str, float]],
    rows: list[list[object]],
    empty_text: str,
) -> bytes:
    _register_fonts()
    styles = _styles()
    buffer = BytesIO()
    generated_at = datetime.now().astimezone().strftime("%d.%m.%Y %H:%M")

    def draw_footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont(FONT_NAME, 8)
        canvas.setFillColor(colors.HexColor("#6b7b86"))
        canvas.drawString(REPORT_MARGIN, 8 * mm, f"Сформировано: {generated_at}")
        canvas.drawRightString(
            REPORT_PAGE_WIDTH - REPORT_MARGIN, 8 * mm, f"Страница {doc.page}"
        )
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=REPORT_MARGIN,
        rightMargin=REPORT_MARGIN,
        topMargin=12 * mm,
        bottomMargin=16 * mm,
        title=title,
        author="Информационная система учёта диспансеризации и профилактических осмотров",
    )
    story: list = [
        Paragraph(_escape(title), styles["title"]),
        Paragraph(
            "Информационная система учёта диспансеризации и профилактических осмотров",
            styles["subtitle"],
        ),
    ]
    story.extend(Paragraph(_escape(line), styles["meta"]) for line in metadata)
    story.append(Spacer(1, 4 * mm))
    if rows:
        story.append(_report_table(columns, rows, styles))
    else:
        story.append(Paragraph(_escape(empty_text), styles["empty"]))
    story.append(Spacer(1, 5 * mm))
    story.append(
        Paragraph(
            "Отчёт сформирован автоматически на основании данных информационной системы.",
            styles["empty"],
        )
    )
    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return buffer.getvalue()


def _period_text(date_from: date, date_to: date) -> str:
    return f"Период: {_format_date(date_from)} — {_format_date(date_to)}"


def _filters_text(filters: list[tuple[str, str]]) -> str:
    if not filters:
        return "Фильтры: не заданы"
    return "Фильтры: " + "; ".join(f"{label}: {value}" for label, value in filters)


def _due_status_text(value: str) -> str:
    labels = {
        "never": "Не проходил",
        "overdue": "Просрочено",
        "due": "Подлежит в периоде",
    }
    return labels.get(value, value)


def _person_full_name(surname: str, first_name: str, patronymic: str | None) -> str:
    return _full_name(surname, first_name, patronymic)


def build_due_dispensary_pdf(report: DueDispensaryReport) -> bytes:
    metadata = [
        _period_text(report.date_from, report.date_to),
        (
            f"Вид осмотра: {report.exam_type.name} "
            f"(периодичность: {report.exam_type.periodicity_months} мес.)"
        ),
        f"Подлежит осмотру в периоде или имеет просрочку: {report.total}",
    ]
    columns = [
        ("Пациент", 3.4),
        ("Дата рождения", 1.55),
        ("Полис ОМС", 2.7),
        ("Телефон", 1.9),
        ("Последний осмотр", 1.55),
        ("Следующая дата", 1.55),
        ("Статус", 2.05),
        ("Плановый осмотр", 1.55),
        ("Врач", 2.7),
    ]
    rows = [
        [
            item.patient.full_name,
            _format_date(item.patient.birth_date),
            item.patient.oms_policy,
            item.patient.phone,
            _format_date(item.last_exam_date),
            _format_date(item.next_due_date),
            _due_status_text(item.status),
            _format_date(item.planned_exam_date),
            item.planned_doctor_name,
        ]
        for item in report.items
    ]
    return _build_report_pdf(
        title="Отчёт: пациенты, подлежащие диспансеризации",
        metadata=metadata,
        columns=columns,
        rows=rows,
        empty_text="Пациенты, подлежащие осмотру в выбранном периоде, не найдены.",
    )


def build_exams_report_pdf(
    report: ExamReport,
    filters: list[tuple[str, str]] | None = None,
) -> bytes:
    summary = report.summary
    metadata = [
        _period_text(report.date_from, report.date_to),
        _filters_text(filters or []),
        (
            f"Всего осмотров: {summary.total}; завершено: {summary.completed}; "
            f"не завершено: {summary.unfinished}; запланировано: {summary.planned}; "
            f"неявок: {summary.no_show}"
        ),
    ]
    columns = [
        ("Плановая дата", 1.55),
        ("Фактическая дата", 1.55),
        ("Пациент", 3.1),
        ("Вид осмотра", 2.6),
        ("Врач", 3.0),
        ("Статус", 1.8),
    ]
    rows = [
        [
            _format_date(exam.planned_date),
            _format_date(exam.actual_date),
            _person_full_name(
                exam.patient.surname,
                exam.patient.first_name,
                exam.patient.patronymic,
            ),
            exam.exam_type.name,
            _person_full_name(
                exam.doctor.user.surname,
                exam.doctor.user.first_name,
                exam.doctor.user.patronymic,
            ),
            exam.exam_status.name,
        ]
        for exam in report.items
    ]
    return _build_report_pdf(
        title="Отчёт по осмотрам за период",
        metadata=metadata,
        columns=columns,
        rows=rows,
        empty_text="За выбранный период осмотры не найдены.",
    )


def build_assignments_report_pdf(
    report: AssignmentReport,
    filters: list[tuple[str, str]] | None = None,
) -> bytes:
    summary = report.summary
    metadata = [
        _period_text(report.date_from, report.date_to),
        _filters_text(filters or []),
        f"Назначений за период: {summary.total}",
    ]
    if summary.by_status:
        metadata.append(
            "По статусам: "
            + "; ".join(
                f"{status.status_name} — {status.count}"
                for status in summary.by_status
            )
        )
    if summary.undated_count:
        metadata.append(
            f"Назначений без даты вне выбранного периода: {summary.undated_count}"
        )
    columns = [
        ("Дата назначения", 1.5),
        ("Пациент", 2.9),
        ("Услуга", 3.8),
        ("Тип услуги", 1.6),
        ("Врач", 2.8),
        ("Срок, дней", 1.1),
        ("Статус", 1.7),
    ]
    rows = []
    for assignment in report.items:
        service = assignment.service
        service_text = service.service_code
        if service.name:
            service_text += f" — {service.name}"
        rows.append(
            [
                _format_date(assignment.assigned_date),
                _person_full_name(
                    assignment.patient.surname,
                    assignment.patient.first_name,
                    assignment.patient.patronymic,
                ),
                service_text,
                service.service_type.name,
                _person_full_name(
                    assignment.doctor.user.surname,
                    assignment.doctor.user.first_name,
                    assignment.doctor.user.patronymic,
                ),
                service.execution_days,
                assignment.assignment_status.name,
            ]
        )
    return _build_report_pdf(
        title="Отчёт по назначениям за период",
        metadata=metadata,
        columns=columns,
        rows=rows,
        empty_text="За выбранный период назначения не найдены.",
    )
