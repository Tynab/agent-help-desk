from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "change-this-secret-in-production-32-plus"
DEV_APPROVER_PASSWORD = "ChangeMe123!"
DEV_ENVIRONMENTS = {"development", "dev", "local", "test"}
MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    app_name: str = "AI Service Desk API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    frontend_origin: str = "http://localhost:3000,http://127.0.0.1:3000"
    demo_mode: bool = True
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    database_url: str = "sqlite:///./servicedesk.db"
    langgraph_database_url: str = ""
    langgraph_db_path: str = "langgraph_checkpoints.db"
    jwt_secret: str = DEV_JWT_SECRET
    access_token_expire_minutes: int = 1440
    seed_approver_email: str = "approver@nexadesk.local"
    seed_approver_password: str = DEV_APPROVER_PASSWORD
    seed_approver_name: str = "Security Approver"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def _check_production_secrets(self) -> "Settings":
        """Refuse to start outside development with demo secrets or a weak JWT key."""
        if self.is_development:
            return self
        problems: list[str] = []
        if self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < MIN_JWT_SECRET_LENGTH:
            problems.append(
                f"JWT_SECRET must be a random value of at least {MIN_JWT_SECRET_LENGTH} characters"
            )
        if self.seed_approver_password == DEV_APPROVER_PASSWORD:
            problems.append("SEED_APPROVER_PASSWORD must not use the demo password")
        if problems:
            raise ValueError(
                f"Unsafe configuration for ENVIRONMENT={self.environment!r}: " + "; ".join(problems)
            )
        return self

    @property
    def is_development(self) -> bool:
        return self.environment.strip().lower() in DEV_ENVIRONMENTS

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.frontend_origin.split(",") if item.strip()]

    @property
    def use_openai(self) -> bool:
        return not self.demo_mode and bool(self.openai_api_key)

    @property
    def checkpoint_path(self) -> str:
        return str(Path(self.langgraph_db_path).expanduser().resolve())

    @property
    def postgres_checkpoint_url(self) -> str:
        raw = self.langgraph_database_url or self.database_url
        return raw.replace("postgresql+psycopg://", "postgresql://", 1)

    @property
    def uses_postgres_checkpoints(self) -> bool:
        return self.postgres_checkpoint_url.startswith("postgresql://")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
