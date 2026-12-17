"""Application configuration loaded from environment variables."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Планировщик задач API"
    app_version: str = "1.2.1"
    environment: str = "development"
    database_url: str | None = None
    postgres_host: str | None = None
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_user: str = "taskuser"
    postgres_password: str = "taskpass_change_me"
    postgres_db: str = "taskplanner"
    jwt_secret: str = Field(default="dev-secret-change-in-production-32bytes", min_length=32)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_expire_minutes: int = Field(default=1440, gt=0)
    auth_rate_limit_per_minute: int = Field(default=20, ge=0)
    cors_origins: str = "http://localhost:8080,http://127.0.0.1:8080"

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() in {"prod", "production"}

    @property
    def resolved_database_url(self) -> str | URL:
        if self.database_url and self.database_url.strip():
            return self.database_url.strip()
        if self.postgres_host and self.postgres_host.strip():
            return URL.create(
                "postgresql+psycopg",
                username=self.postgres_user,
                password=self.postgres_password,
                host=self.postgres_host.strip(),
                port=self.postgres_port,
                database=self.postgres_db,
            )
        return "sqlite:///./taskplanner.db"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
