from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# Roles that can see every case and decide on human-approval gates.
APPROVER_ROLES = frozenset({"approver", "admin"})


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    employee_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    department: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(30), default="employee", index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    cases: Mapped[list["CaseRecord"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", foreign_keys="CaseRecord.owner_id"
    )


class CaseRecord(Base):
    """One service request.

    The columns hold what the API filters, counts and locks on; ``payload`` keeps the rest of
    the workflow output (plan, policy, trace, messages) as JSON.
    """

    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="processing", server_default="processing", index=True)
    category: Mapped[str | None] = mapped_column(String(20), index=True)
    urgency: Mapped[str | None] = mapped_column(String(20), index=True)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    reviewer_id: Mapped[str | None] = mapped_column(String(36), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner: Mapped[User] = relationship(back_populates="cases", foreign_keys=[owner_id])
