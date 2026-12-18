import logging

from sqlalchemy.exc import IntegrityError

from app.config import DEV_APPROVER_PASSWORD, Settings
from app.database_access import DatabaseAccess
from app.models import User
from app.rate_limit import LoginRateLimiter
from app.schemas import AuthResponse, UserLogin, UserRegister
from app.security import create_access_token, hash_password, verify_password

logger = logging.getLogger(__name__)


class DuplicateUserError(ValueError):
    pass


class InvalidCredentialsError(ValueError):
    pass


class RegistrationClosedError(PermissionError):
    pass


class TooManyAttemptsError(Exception):
    def __init__(self, retry_after: int):
        super().__init__("Too many failed login attempts")
        self.retry_after = retry_after


DUPLICATE_MESSAGE = "Email hoặc mã nhân viên đã được sử dụng"


def register_user(payload: UserRegister, data: DatabaseAccess, settings: Settings) -> AuthResponse:
    email = payload.email.strip().lower()
    if not settings.allow_self_registration:
        raise RegistrationClosedError("Tự đăng ký đang tắt. Vui lòng liên hệ quản trị viên để được cấp tài khoản.")
    domains = settings.registration_domains
    if domains and email.rsplit("@", 1)[-1] not in domains:
        raise RegistrationClosedError("Chỉ email công ty mới được tự đăng ký.")
    employee_id = payload.employee_id.strip().upper()
    if data.find_user_by_email_or_employee_id(email, employee_id):
        raise DuplicateUserError(DUPLICATE_MESSAGE)
    user = User(
        email=email,
        employee_id=employee_id,
        full_name=payload.full_name.strip(),
        department=payload.department.strip(),
        role="employee",
        password_hash=hash_password(payload.password),
    )
    try:
        data.create_user(user)
    except IntegrityError as exc:
        data.rollback()
        raise DuplicateUserError(DUPLICATE_MESSAGE) from exc
    return AuthResponse(access_token=create_access_token(user.id), user=user)


def login_user(
    payload: UserLogin,
    data: DatabaseAccess,
    limiter: LoginRateLimiter,
    client_ip: str | None,
) -> AuthResponse:
    email = payload.email.strip().lower()
    retry_after = limiter.retry_after(email, client_ip)
    if retry_after:
        raise TooManyAttemptsError(retry_after)
    user = data.get_user_by_email(email)
    # verify_password still runs bcrypt when the user is missing (constant-ish timing).
    if not verify_password(payload.password, user.password_hash if user else None) or not user:
        limiter.record_failure(email, client_ip)
        raise InvalidCredentialsError("Email hoặc mật khẩu không đúng")
    limiter.reset(email)
    return AuthResponse(access_token=create_access_token(user.id), user=user)


def seed_approver(settings: Settings, data: DatabaseAccess) -> None:
    """Create the configured approver, or bring an existing one in line with the settings.

    The account is found by its employee id, so changing SEED_APPROVER_EMAIL updates the email
    instead of trying to create a second "SEC-APPROVER". Outside development, an approver that
    still has the demo password gets the configured password, so a database first started with
    the demo defaults does not keep a publicly known approver password in production.
    """
    email = settings.seed_approver_email.strip().lower()
    employee_id = settings.seed_approver_employee_id.strip().upper()
    user = data.get_user_by_employee_id(employee_id) or data.get_user_by_email(email)
    if user is None:
        data.create_user(
            User(
                email=email,
                employee_id=employee_id,
                full_name=settings.seed_approver_name,
                department="Security Operations",
                role="approver",
                password_hash=hash_password(settings.seed_approver_password),
            )
        )
        return

    changed = False
    if user.email != email:
        owner = data.get_user_by_email(email)
        if owner is None:
            user.email = email
            changed = True
        else:
            logger.warning("SEED_APPROVER_EMAIL %s already belongs to another user; leaving it unchanged", email)
    if not settings.is_development and verify_password(DEV_APPROVER_PASSWORD, user.password_hash):
        user.password_hash = hash_password(settings.seed_approver_password)
        changed = True
        logger.warning("Seed approver still had the demo password; replaced it with SEED_APPROVER_PASSWORD")
    if changed:
        data.save_user(user)
