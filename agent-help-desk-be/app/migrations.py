"""Apply Alembic migrations on startup."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.database import engine

BACKEND_ROOT = Path(__file__).resolve().parent.parent
BASELINE_REVISION = "0001"


def alembic_config() -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    return config


def run_migrations() -> None:
    config = alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        tables = set(inspect(connection).get_table_names())
        if "alembic_version" not in tables and "cases" in tables:
            # Database created by an earlier version with create_all(): it already matches
            # the baseline, so record that instead of trying to create the tables again.
            command.stamp(config, BASELINE_REVISION)
        command.upgrade(config, "head")
