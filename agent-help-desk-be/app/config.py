from functools import lru_cache
from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "change-this-secret-in-production-32-plus"
DEV_APPROVER_PASSWORD = "ChangeMe123!"
DEV_ENVIRONMENTS = {"development", "dev", "local", "test"}
MIN_JWT_SECRET_LENGTH = 32


def normalise_database_url(url: str) -> str:
    """Accept the common PostgreSQL URL spellings and use the psycopg 3 driver for all of them."""
    for prefix in ("postgres://", "postgresql://", "postgresql+psycopg2://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Settings(BaseSettings):
    app_name: str = "AI Service Desk API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    frontend_origin: str = "http://localhost:3000,http://127.0.0.1:3000"
    demo_mode: bool = True
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    # Each LLM call gives up after this many seconds and retries at most this many times.
    openai_timeout_seconds: float = 30.0
    openai_max_retries: int = 2
    database_url: str = "sqlite:///./servicedesk.db"
    langgraph_database_url: str = ""
    langgraph_db_path: str = "langgraph_checkpoints.db"
    jwt_secret: str = DEV_JWT_SECRET
    access_token_expire_minutes: int = 480
    seed_approver_email: str = "approver@nexadesk.local"
    seed_approver_password: str = DEV_APPROVER_PASSWORD
    seed_approver_name: str = "Security Approver"
    seed_approver_employee_id: str = "SEC-APPROVER"
    # Self-service sign-up. Restrict it to company domains (comma separated) or turn it off.
    allow_self_registration: bool = True
    registration_email_domains: str = ""
    # Failed logins allowed per email (and, more loosely, per client IP) within the window.
    login_max_failures: int = 5
    login_max_failures_per_ip: int = 50
    login_window_seconds: int = 900
    # A case still "processing" after this long is treated as abandoned (e.g. the process died).
    workflow_stale_after_seconds: int = 600

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("database_url", "langgraph_database_url")
    @classmethod
    def _normalise_database_url(cls, value: str) -> str:
        return normalise_database_url(value.strip())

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
    def registration_domains(self) -> set[str]:
        return {
            item.strip().lower().lstrip("@")
            for item in self.registration_email_domains.split(",")
            if item.strip()
        }

    @property
    def use_openai(self) -> bool:
        return not self.demo_mode and bool(self.openai_api_key)

    @property
    def checkpoint_path(self) -> str:
        return str(Path(self.langgraph_db_path).expanduser().resolve())

    @property
    def postgres_checkpoint_url(self) -> str:
        # LangGraph's PostgresSaver takes a plain libpq URL.
        raw = self.langgraph_database_url or self.database_url
        return raw.replace("postgresql+psycopg://", "postgresql://", 1)

    @property
    def uses_postgres_checkpoints(self) -> bool:
        return self.postgres_checkpoint_url.startswith("postgresql://")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
