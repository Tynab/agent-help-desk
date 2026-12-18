from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Protocol

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.sqlite import SqliteSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import Settings


class _Closable(Protocol):
    def close(self) -> None: ...


@dataclass
class CheckpointerHandle:
    saver: BaseCheckpointSaver
    resource: _Closable

    def close(self) -> None:
        self.resource.close()


def create_checkpointer(settings: Settings) -> CheckpointerHandle:
    if settings.uses_postgres_checkpoints:
        # A pool (instead of one shared connection) survives database restarts and
        # lets concurrent requests read/write checkpoints without blocking each other.
        pool = ConnectionPool(
            settings.postgres_checkpoint_url,
            min_size=1,
            max_size=10,
            kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
            check=ConnectionPool.check_connection,
            open=True,
        )
        saver = PostgresSaver(pool)
        saver.setup()
        return CheckpointerHandle(saver=saver, resource=pool)

    connection = sqlite3.connect(settings.checkpoint_path, check_same_thread=False)
    saver = SqliteSaver(connection)
    saver.setup()
    return CheckpointerHandle(saver=saver, resource=connection)
