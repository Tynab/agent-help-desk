from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.orm import Session

from app.models import APPROVER_ROLES, CaseRecord, User


def _plain(value: str) -> str:
    # Status enums are StrEnums; bind their plain value (psycopg would otherwise send the name).
    return str(getattr(value, "value", value))


@dataclass(frozen=True)
class CaseCounts:
    total: int
    completed: int
    pending_approval: int
    rejected: int
    critical: int
    automated: int


class DatabaseAccess:
    """The only application-facing gateway to persisted data (PostgreSQL or SQLite)."""

    def __init__(self, session: Session):
        self.session = session

    # -- transactions -------------------------------------------------------------------
    def release(self) -> None:
        """End the current transaction so its pooled connection goes back to the pool.

        Called before long-running work (LLM calls) so a slow model cannot exhaust the pool.
        Loaded objects stay usable because the session does not expire them on commit.
        """
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()

    # -- users --------------------------------------------------------------------------
    def get_user_by_id(self, user_id: str) -> User | None:
        return self.session.get(User, user_id)

    def get_user_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))

    def get_user_by_employee_id(self, employee_id: str) -> User | None:
        return self.session.scalar(select(User).where(User.employee_id == employee_id))

    def find_user_by_email_or_employee_id(self, email: str, employee_id: str) -> User | None:
        return self.session.scalar(
            select(User).where(or_(User.email == email, User.employee_id == employee_id))
        )

    def create_user(self, user: User) -> User:
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user

    def save_user(self, user: User) -> User:
        self.session.add(user)
        self.session.commit()
        return user

    # -- cases --------------------------------------------------------------------------
    def create_case(self, record: CaseRecord) -> CaseRecord:
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def update_case(self, record: CaseRecord) -> CaseRecord:
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def get_case(self, case_id: str) -> CaseRecord | None:
        return self.session.get(CaseRecord, case_id, populate_existing=True)

    def claim_case(self, case_id: str, from_statuses: Iterable[str], to_status: str, now: datetime) -> bool:
        """Atomically move a case between statuses; False if another request got there first.

        A single conditional UPDATE is atomic on both PostgreSQL and SQLite, so two approvers
        (or two retries) racing on the same case cannot both win.
        """
        result = self.session.execute(
            update(CaseRecord)
            .where(CaseRecord.id == case_id, CaseRecord.status.in_([_plain(item) for item in from_statuses]))
            .values(status=_plain(to_status), updated_at=now)
            .execution_options(synchronize_session=False)
        )
        self.session.commit()
        return result.rowcount == 1

    def _visible_to(self, user: User):
        statement = select(CaseRecord)
        if user.role not in APPROVER_ROLES:
            statement = statement.where(CaseRecord.owner_id == user.id)
        return statement

    def list_cases_for(
        self,
        user: User,
        *,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[CaseRecord], int]:
        statement = self._visible_to(user)
        if status:
            statement = statement.where(CaseRecord.status == _plain(status))
        total = self.session.scalar(select(func.count()).select_from(statement.subquery())) or 0
        rows = self.session.scalars(
            statement.order_by(CaseRecord.created_at.desc(), CaseRecord.id).limit(limit).offset(offset)
        ).all()
        return list(rows), total

    def list_cases_with_status(self, status: str) -> list[CaseRecord]:
        return list(self.session.scalars(select(CaseRecord).where(CaseRecord.status == _plain(status))).all())

    def count_cases_for(self, user: User) -> CaseCounts:
        def count_when(condition) -> object:
            return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)

        visible = self._visible_to(user).subquery()
        row = self.session.execute(
            select(
                func.count(),
                count_when(visible.c.status == "completed"),
                count_when(visible.c.status == "pending_approval"),
                count_when(visible.c.status == "rejected"),
                count_when(visible.c.urgency == "critical"),
                count_when((visible.c.status == "completed") & (visible.c.approval_required.is_(False))),
            ).select_from(visible)
        ).one()
        return CaseCounts(*(int(value) for value in row))
