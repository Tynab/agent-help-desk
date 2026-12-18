from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.security import BCRYPT_MAX_BYTES, password_fits_bcrypt


def _ensure_utc(value: datetime) -> datetime:
    # SQLite drops timezone info; every timestamp we store is UTC, so say so in the API.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


UtcDateTime = Annotated[datetime, AfterValidator(_ensure_utc)]


class Category(StrEnum):
    IT = "it"
    HR = "hr"
    FINANCE = "finance"
    SECURITY = "security"
    GENERAL = "general"


class Urgency(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CaseStatus(StrEnum):
    PROCESSING = "processing"
    PENDING_APPROVAL = "pending_approval"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"


class CaseCreate(BaseModel):
    request: str = Field(min_length=12, max_length=4000)
    asset_id: str | None = Field(default=None, max_length=100)

    @field_validator("request")
    @classmethod
    def _strip_request(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 12:
            raise ValueError("Request must contain at least 12 non-blank characters")
        return value

    @field_validator("asset_id")
    @classmethod
    def _blank_asset_is_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


MIN_REJECTION_NOTE_LENGTH = 3


class ApprovalRequest(BaseModel):
    approved: bool
    note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def _rejection_needs_reason(self) -> "ApprovalRequest":
        self.note = self.note.strip()
        if not self.approved and len(self.note) < MIN_REJECTION_NOTE_LENGTH:
            raise ValueError("A rejection needs a short reason in note")
        return self


class UserRegister(BaseModel):
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=255)
    employee_id: str = Field(min_length=2, max_length=50)
    full_name: str = Field(min_length=2, max_length=120)
    department: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=8, max_length=BCRYPT_MAX_BYTES)

    @field_validator("employee_id", "full_name", "department")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Must contain at least 2 non-blank characters")
        return value

    @field_validator("password")
    @classmethod
    def _password_fits_bcrypt(cls, value: str) -> str:
        if not password_fits_bcrypt(value):
            raise ValueError(f"Password must be at most {BCRYPT_MAX_BYTES} bytes in UTF-8")
        return value


class UserLogin(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=256)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    employee_id: str
    full_name: str
    department: str
    role: str
    created_at: UtcDateTime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class CaseResponse(BaseModel):
    id: str
    created_at: UtcDateTime
    updated_at: UtcDateTime
    employee_id: str
    employee_name: str
    department: str
    request: str
    asset_id: str | None = None
    category: Category | None = None
    urgency: Urgency | None = None
    confidence: float | None = None
    policy_context: str = ""
    action_plan: list[str] = Field(default_factory=list)
    approval_required: bool = False
    approval_reason: str = ""
    approval_status: str = "not_required"
    reviewer: str = ""
    approval_note: str = ""
    execution_result: str = ""
    final_response: str = ""
    status: CaseStatus
    trace: list[str] = Field(default_factory=list)
    interrupt_payload: dict | None = None


class DashboardStats(BaseModel):
    total: int
    completed: int
    pending_approval: int
    critical: int
    automation_rate: int


class HealthResponse(BaseModel):
    status: str
    mode: str
    model: str
    database: str


class AuthConfigResponse(BaseModel):
    allow_registration: bool
