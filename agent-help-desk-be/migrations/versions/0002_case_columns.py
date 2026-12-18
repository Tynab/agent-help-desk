"""Promote status, category, urgency and approval fields from the JSON payload to columns.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-18
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_cases = sa.table(
    "cases",
    sa.column("id", sa.String),
    sa.column("payload", sa.JSON),
    sa.column("status", sa.String),
    sa.column("category", sa.String),
    sa.column("urgency", sa.String),
    sa.column("approval_required", sa.Boolean),
)


def upgrade() -> None:
    with op.batch_alter_table("cases") as batch:
        batch.add_column(sa.Column("status", sa.String(30), nullable=False, server_default="processing"))
        batch.add_column(sa.Column("category", sa.String(20), nullable=True))
        batch.add_column(sa.Column("urgency", sa.String(20), nullable=True))
        batch.add_column(sa.Column("approval_required", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("reviewer_id", sa.String(36), nullable=True))
    op.create_index("ix_cases_status", "cases", ["status"])
    op.create_index("ix_cases_category", "cases", ["category"])
    op.create_index("ix_cases_urgency", "cases", ["urgency"])
    op.create_index("ix_cases_reviewer_id", "cases", ["reviewer_id"])

    bind = op.get_bind()
    for case_id, payload in bind.execute(sa.select(_cases.c.id, _cases.c.payload)).all():
        if isinstance(payload, str):
            payload = json.loads(payload)
        payload = payload or {}
        bind.execute(
            _cases.update()
            .where(_cases.c.id == case_id)
            .values(
                status=payload.get("status") or "completed",
                category=payload.get("category"),
                urgency=payload.get("urgency"),
                approval_required=bool(payload.get("approval_required")),
            )
        )


def downgrade() -> None:
    for name in ("ix_cases_reviewer_id", "ix_cases_urgency", "ix_cases_category", "ix_cases_status"):
        op.drop_index(name, table_name="cases")
    with op.batch_alter_table("cases") as batch:
        for column in ("reviewer_id", "approval_required", "urgency", "category", "status"):
            batch.drop_column(column)
