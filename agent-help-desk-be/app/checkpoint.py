from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.sqlite import SqliteSaver
from psycopg import Connection
from psycopg.rows import dict_row

from app.config import Settings


@dataclass
class CheckpointerHandle:
    saver: BaseCheckpointSaver
    connection: Any

    def close(self) -> None:
        self.connection.close()


def create_checkpointer(settings: Settings) -> CheckpointerHandle:
    if settings.postgres_checkpoint_url.startswith("postgresql://"):
        connection = Connection.connect(
            settings.postgres_checkpoint_url,
            autocommit=True,
            prepare_threshold=0,
            row_factory=dict_row,
        )
        saver = PostgresSaver(connection)
        saver.setup()
        return CheckpointerHandle(saver=saver, connection=connection)

    connection = sqlite3.connect(settings.checkpoint_path, check_same_thread=False)
    saver = SqliteSaver(connection)
    saver.setup()
    return CheckpointerHandle(saver=saver, connection=connection)
