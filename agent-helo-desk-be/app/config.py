from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    jwt_secret: str = "change-this-secret-in-production-32-plus"
    access_token_expire_minutes: int = 1440
    seed_approver_email: str = "approver@nexadesk.local"
    seed_approver_password: str = "ChangeMe123!"
    seed_approver_name: str = "Security Approver"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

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


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
