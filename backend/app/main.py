import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.routers import (
    assignments,
    auth,
    directories,
    doctors,
    exams,
    patients,
    reports,
    users,
)

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="API информационной системы учёта диспансеризации и профилактических осмотров",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

VALIDATION_MESSAGES = {
    "missing": "обязательное поле",
    "string_too_short": "слишком короткое значение",
    "string_too_long": "слишком длинное значение",
    "string_type": "ожидается строка",
    "int_parsing": "ожидается целое число",
    "int_type": "ожидается целое число",
    "bool_parsing": "ожидается логическое значение",
    "bool_type": "ожидается логическое значение",
    "date_parsing": "ожидается дата в формате ГГГГ-ММ-ДД",
    "date_from_datetime_parsing": "ожидается дата в формате ГГГГ-ММ-ДД",
    "date_type": "ожидается дата в формате ГГГГ-ММ-ДД",
    "greater_than": "значение меньше допустимого",
    "greater_than_equal": "значение меньше допустимого",
    "less_than": "значение больше допустимого",
    "less_than_equal": "значение больше допустимого",
    "list_type": "ожидается список",
}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    error_type = first.get("type", "")
    location = ".".join(
        str(part) for part in first.get("loc", ()) if part not in ("body", "query", "path")
    )
    if error_type == "value_error":
        message = str(first.get("ctx", {}).get("error", "некорректное значение"))
    else:
        message = VALIDATION_MESSAGES.get(error_type, "некорректное значение")
    detail = f"Поле «{location}»: {message}" if location else f"Некорректные данные: {message}"
    return JSONResponse(
        status_code=422,
        content={"detail": detail, "errors": jsonable_encoder(errors)},
    )


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.get("/api/health", tags=["Служебные"], summary="Проверка доступности API")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(directories.router)
app.include_router(users.router)
app.include_router(doctors.admin_router)
app.include_router(doctors.router)
app.include_router(patients.router)
app.include_router(exams.router)
app.include_router(assignments.router)
app.include_router(reports.router)

BASE_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = Path(os.getenv("FRONTEND_DIST", str(BASE_DIR / "static"))).resolve()
if (DIST_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str):
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Эндпоинт API не найден")
    if DIST_DIR.is_dir():
        candidate = (DIST_DIR / full_path).resolve()
        if DIST_DIR in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        index_file = DIST_DIR / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Клиентская часть не собрана. Выполните сборку frontend или используйте Vite dev server.",
    )
