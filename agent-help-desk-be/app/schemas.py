from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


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


class ApprovalRequest(BaseModel):
    approved: bool
    note: str = Field(default="", max_length=1000)


class UserRegister(BaseModel):
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=255)
    employee_id: str = Field(min_length=2, max_length=50)
    full_name: str = Field(min_length=2, max_length=120)
    department: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=8, max_length=72)


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    employee_id: str
    full_name: str
    department: str
    role: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class CaseResponse(BaseModel):
    id: str
    created_at: datetime
    updated_at: datetime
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
