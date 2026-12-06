from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://servicedesk:servicedesk@db:5432/servicedesk"
    secret_key: str = "dev-insecure-secret"
    session_ttl_hours: int = 12
    uploads_dir: str = "/data/uploads"
    frontend_origin: str = "http://localhost:5173"
    seed_on_start: bool = False
    seed_default_password: str | None = None
    max_upload_mb: int = 10
    max_attachments_per_order: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
