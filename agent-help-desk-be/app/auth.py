from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.database_access import DatabaseAccess
from app.models import User
from app.schemas import AuthResponse, UserLogin, UserRegister
from app.security import create_access_token, hash_password, verify_password


class DuplicateUserError(ValueError):
    pass


class InvalidCredentialsError(ValueError):
    pass


def register_user(payload: UserRegister, data: DatabaseAccess) -> AuthResponse:
    email = payload.email.strip().lower()
    employee_id = payload.employee_id.strip().upper()
    existing = data.find_user_by_email_or_employee_id(email, employee_id)
    if existing:
        raise DuplicateUserError("Email hoặc mã nhân viên đã được sử dụng")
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
        raise DuplicateUserError("Email hoặc mã nhân viên đã được sử dụng") from exc
    return AuthResponse(access_token=create_access_token(user.id), user=user)


def login_user(payload: UserLogin, data: DatabaseAccess) -> AuthResponse:
    user = data.get_user_by_email(payload.email.strip().lower())
    # verify_password still runs bcrypt when the user is missing (constant-ish timing).
    if not verify_password(payload.password, user.password_hash if user else None) or not user:
        raise InvalidCredentialsError("Email hoặc mật khẩu không đúng")
    return AuthResponse(access_token=create_access_token(user.id), user=user)


def seed_approver(settings: Settings, data: DatabaseAccess) -> None:
    email = settings.seed_approver_email.strip().lower()
    if data.get_user_by_email(email):
        return
    data.create_user(
        User(
            email=email,
            employee_id="SEC-APPROVER",
            full_name=settings.seed_approver_name,
            department="Security Operations",
            role="approver",
            password_hash=hash_password(settings.seed_approver_password),
        )
    )
