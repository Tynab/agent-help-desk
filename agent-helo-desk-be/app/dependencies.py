from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.database_access import DatabaseAccess
from app.models import User
from app.security import decode_access_token


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
Database = Annotated[Session, Depends(get_db)]


def get_database_access(db: Database) -> DatabaseAccess:
    return DatabaseAccess(db)


DataAccess = Annotated[DatabaseAccess, Depends(get_database_access)]


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], data: DataAccess) -> User:
    user_id = decode_access_token(token)
    user = data.get_user_by_id(user_id) if user_id else None
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_approver(current_user: CurrentUser) -> User:
    if current_user.role not in {"approver", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approver role required",
        )
    return current_user


ApproverUser = Annotated[User, Depends(require_approver)]
