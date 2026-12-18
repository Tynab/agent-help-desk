from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.database_access import DatabaseAccess
from app.models import APPROVER_ROLES, User
from app.security import decode_access_token

# Login takes JSON, not an OAuth2 form, so a plain bearer scheme matches the API and
# lets Swagger UI's "Authorize" button accept a pasted access token.
bearer_scheme = HTTPBearer(auto_error=False, description="Access token from /auth/login")
Database = Annotated[Session, Depends(get_db)]


def get_database_access(db: Database) -> DatabaseAccess:
    return DatabaseAccess(db)


DataAccess = Annotated[DatabaseAccess, Depends(get_database_access)]


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    data: DataAccess,
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    user_id = decode_access_token(credentials.credentials)
    user = data.get_user_by_id(user_id) if user_id else None
    if not user:
        raise _unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_approver(current_user: CurrentUser) -> User:
    if current_user.role not in APPROVER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approver role required",
        )
    return current_user


ApproverUser = Annotated[User, Depends(require_approver)]
