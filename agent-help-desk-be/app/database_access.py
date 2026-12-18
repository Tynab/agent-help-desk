from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import APPROVER_ROLES, CaseRecord, User


class DatabaseAccess:
    """The only application-facing gateway to persisted data (PostgreSQL or SQLite)."""

    def __init__(self, session: Session):
        self.session = session

    def get_user_by_id(self, user_id: str) -> User | None:
        return self.session.get(User, user_id)

    def get_user_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))

    def find_user_by_email_or_employee_id(self, email: str, employee_id: str) -> User | None:
        return self.session.scalar(
            select(User).where(or_(User.email == email, User.employee_id == employee_id))
        )

    def create_user(self, user: User) -> User:
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user

    def rollback(self) -> None:
        self.session.rollback()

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

    def get_case(self, case_id: str, *, for_update: bool = False) -> CaseRecord | None:
        # for_update takes a row lock on PostgreSQL (ignored by SQLite).
        return self.session.get(CaseRecord, case_id, with_for_update=True if for_update else None)

    def list_cases_for(self, user: User) -> list[CaseRecord]:
        statement = select(CaseRecord).order_by(CaseRecord.created_at.desc())
        if user.role not in APPROVER_ROLES:
            statement = statement.where(CaseRecord.owner_id == user.id)
        return list(self.session.scalars(statement).all())
