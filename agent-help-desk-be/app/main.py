from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import (
    DuplicateUserError,
    InvalidCredentialsError,
    RegistrationClosedError,
    TooManyAttemptsError,
    login_user,
    register_user,
    seed_approver,
)
from app.config import settings
from app.database import SessionLocal, database_is_reachable
from app.database_access import DatabaseAccess
from app.dependencies import ApproverUser, CurrentUser, DataAccess
from app.migrations import run_migrations
from app.observability import RequestIdMiddleware, configure_logging
from app.rate_limit import LoginRateLimiter
from app.schemas import (
    ApprovalRequest,
    AuthConfigResponse,
    AuthResponse,
    CaseCreate,
    CaseResponse,
    CaseStatus,
    DashboardStats,
    HealthResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.service import CaseNotFoundError, InvalidCaseStateError, SelfApprovalError, ServiceDeskService

configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migrations()
    with SessionLocal() as db:
        seed_approver(settings, DatabaseAccess(db))
    app.state.service = ServiceDeskService(settings, SessionLocal)
    app.state.login_limiter = LoginRateLimiter(
        settings.login_max_failures, settings.login_max_failures_per_ip, settings.login_window_seconds
    )
    app.state.service.recover_stale_cases()
    yield
    app.state.service.close()


app = FastAPI(
    title=settings.app_name,
    version="2.1.0",
    description="Human-in-the-loop Service Desk API powered by LangGraph, OpenAI and PostgreSQL.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # Auth uses a bearer header, not cookies, so credentialed CORS is not needed.
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Total-Count", "X-Request-ID"],
)
app.add_middleware(RequestIdMiddleware)


def get_service(request: Request) -> ServiceDeskService:
    return request.app.state.service


DeskService = Annotated[ServiceDeskService, Depends(get_service)]
CASE_NOT_FOUND = "Case not found"


def health() -> JSONResponse:
    database_ok = database_is_reachable()
    body = HealthResponse(
        status="ok" if database_ok else "degraded",
        mode="openai" if settings.use_openai else "demo",
        model=settings.openai_model,
        database="ok" if database_ok else "unavailable",
    )
    return JSONResponse(body.model_dump(), status_code=200 if database_ok else 503)


app.add_api_route("/health", health, methods=["GET"], response_model=HealthResponse, tags=["health"])
app.add_api_route(f"{settings.api_prefix}/health", health, methods=["GET"], response_model=HealthResponse, tags=["health"])


@app.get(f"{settings.api_prefix}/auth/config", response_model=AuthConfigResponse)
def auth_config() -> AuthConfigResponse:
    return AuthConfigResponse(allow_registration=settings.allow_self_registration)


@app.post(f"{settings.api_prefix}/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: UserRegister, data: DataAccess) -> AuthResponse:
    try:
        return register_user(payload, data, settings)
    except RegistrationClosedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except DuplicateUserError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post(f"{settings.api_prefix}/auth/login", response_model=AuthResponse)
def login(payload: UserLogin, data: DataAccess, request: Request) -> AuthResponse:
    client_ip = request.client.host if request.client else None
    try:
        return login_user(payload, data, request.app.state.login_limiter, client_ip)
    except TooManyAttemptsError as exc:
        raise HTTPException(
            status_code=429,
            detail="Đăng nhập sai quá nhiều lần. Vui lòng thử lại sau.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get(f"{settings.api_prefix}/auth/me", response_model=UserResponse)
def me(current_user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(current_user)


@app.post(f"{settings.api_prefix}/cases", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    payload: CaseCreate,
    current_user: CurrentUser,
    data: DataAccess,
    service: DeskService,
    background: BackgroundTasks,
) -> CaseResponse:
    """Record the request and start the workflow in the background (status starts as processing)."""
    return service.create_case(payload, current_user, data, background.add_task)


@app.get(f"{settings.api_prefix}/cases", response_model=list[CaseResponse])
def list_cases(
    current_user: CurrentUser,
    data: DataAccess,
    service: DeskService,
    response: Response,
    case_status: Annotated[CaseStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[CaseResponse]:
    """Newest first. The total number of matching cases is in the X-Total-Count header."""
    items, total = service.list_cases(current_user, data, status=case_status, limit=limit, offset=offset)
    response.headers["X-Total-Count"] = str(total)
    return items


@app.get(f"{settings.api_prefix}/cases/{{case_id}}", response_model=CaseResponse)
def get_case(case_id: str, current_user: CurrentUser, data: DataAccess, service: DeskService) -> CaseResponse:
    try:
        return service.get_case(case_id, current_user, data)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail=CASE_NOT_FOUND) from exc


@app.post(
    f"{settings.api_prefix}/cases/{{case_id}}/approval",
    response_model=CaseResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def approve_case(
    case_id: str,
    payload: ApprovalRequest,
    reviewer: ApproverUser,
    data: DataAccess,
    service: DeskService,
    background: BackgroundTasks,
) -> CaseResponse:
    """Record the decision; the workflow resumes in the background (status becomes processing)."""
    try:
        return service.approve_case(case_id, payload, reviewer, data, background.add_task)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail=CASE_NOT_FOUND) from exc
    except SelfApprovalError as exc:
        raise HTTPException(status_code=403, detail="Bạn không thể tự duyệt yêu cầu của chính mình") from exc
    except InvalidCaseStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post(
    f"{settings.api_prefix}/cases/{{case_id}}/retry",
    response_model=CaseResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_case(
    case_id: str,
    current_user: CurrentUser,
    data: DataAccess,
    service: DeskService,
    background: BackgroundTasks,
) -> CaseResponse:
    """Continue a failed case from where its workflow stopped."""
    try:
        return service.retry_case(case_id, current_user, data, background.add_task)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail=CASE_NOT_FOUND) from exc
    except InvalidCaseStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get(f"{settings.api_prefix}/stats", response_model=DashboardStats)
def dashboard_stats(current_user: CurrentUser, data: DataAccess, service: DeskService) -> DashboardStats:
    return service.stats(current_user, data)
