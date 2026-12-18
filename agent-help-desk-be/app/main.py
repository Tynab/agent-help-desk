import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from app.auth import DuplicateUserError, InvalidCredentialsError, login_user, register_user, seed_approver
from app.config import settings
from app.database import SessionLocal, create_database
from app.database_access import DatabaseAccess
from app.dependencies import ApproverUser, CurrentUser, DataAccess
from app.schemas import (
    ApprovalRequest,
    AuthResponse,
    CaseCreate,
    CaseResponse,
    DashboardStats,
    HealthResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.service import CaseNotFoundError, InvalidCaseStateError, ServiceDeskService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_database()
    with SessionLocal() as db:
        seed_approver(settings, DatabaseAccess(db))
    app.state.service = ServiceDeskService(settings)
    yield
    app.state.service.close()


app = FastAPI(
    title=settings.app_name,
    version="2.0.0",
    description="Human-in-the-loop Service Desk API powered by LangGraph, OpenAI and PostgreSQL.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # Auth uses a bearer header, not cookies, so credentialed CORS is not needed.
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def get_service(request: Request) -> ServiceDeskService:
    return request.app.state.service


DeskService = Annotated[ServiceDeskService, Depends(get_service)]


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        mode="openai" if settings.use_openai else "demo",
        model=settings.openai_model,
    )


@app.post(f"{settings.api_prefix}/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: UserRegister, data: DataAccess) -> AuthResponse:
    try:
        return register_user(payload, data)
    except DuplicateUserError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post(f"{settings.api_prefix}/auth/login", response_model=AuthResponse)
def login(payload: UserLogin, data: DataAccess) -> AuthResponse:
    try:
        return login_user(payload, data)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get(f"{settings.api_prefix}/auth/me", response_model=UserResponse)
def me(current_user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(current_user)


@app.post(f"{settings.api_prefix}/cases", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(payload: CaseCreate, current_user: CurrentUser, data: DataAccess, service: DeskService) -> CaseResponse:
    return service.create_case(payload, current_user, data)


@app.get(f"{settings.api_prefix}/cases", response_model=list[CaseResponse])
def list_cases(current_user: CurrentUser, data: DataAccess, service: DeskService) -> list[CaseResponse]:
    return service.list_cases(current_user, data)


@app.get(f"{settings.api_prefix}/cases/{{case_id}}", response_model=CaseResponse)
def get_case(case_id: str, current_user: CurrentUser, data: DataAccess, service: DeskService) -> CaseResponse:
    try:
        return service.get_case(case_id, current_user, data)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found") from exc


@app.post(f"{settings.api_prefix}/cases/{{case_id}}/approval", response_model=CaseResponse)
def approve_case(
    case_id: str,
    payload: ApprovalRequest,
    reviewer: ApproverUser,
    data: DataAccess,
    service: DeskService,
) -> CaseResponse:
    try:
        return service.approve_case(case_id, payload, reviewer, data)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found") from exc
    except InvalidCaseStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get(f"{settings.api_prefix}/stats", response_model=DashboardStats)
def dashboard_stats(current_user: CurrentUser, data: DataAccess, service: DeskService) -> DashboardStats:
    return service.stats(current_user, data)
