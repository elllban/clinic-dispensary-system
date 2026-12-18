from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str = Field(
        default="postgresql+psycopg://clinic:clinic_dev_password@localhost:5432/clinic_db"
    )
    secret_key: str = Field(min_length=16)
    cookie_name: str = "clinic_session"
    cookie_secure: bool = False
    session_max_age_seconds: int = 8 * 60 * 60
    app_name: str = "Информационная система учёта диспансеризации"


@lru_cache
def get_settings() -> Settings:
    return Settings()
