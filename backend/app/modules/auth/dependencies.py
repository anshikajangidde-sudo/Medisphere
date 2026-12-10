from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import UserRole
from app.core.responses import AppError
from app.core.security import decode_access_token
from app.modules.users.models import RevokedToken, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> tuple[User, dict]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            status.HTTP_401_UNAUTHORIZED,
            "AUTHENTICATION_REQUIRED",
            "Authentication credentials were not provided.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise AppError(
            status.HTTP_401_UNAUTHORIZED,
            "INVALID_TOKEN",
            "Authentication token is invalid or expired.",
        ) from exc

    jti = payload.get("jti")
    user_id = payload.get("sub")
    if not jti or not user_id:
        raise AppError(
            status.HTTP_401_UNAUTHORIZED,
            "INVALID_TOKEN",
            "Authentication token is malformed.",
        )

    if db.get(RevokedToken, jti):
        raise AppError(
            status.HTTP_401_UNAUTHORIZED,
            "TOKEN_REVOKED",
            "Session has been signed out.",
        )

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise AppError(
            status.HTTP_401_UNAUTHORIZED,
            "ACCOUNT_UNAVAILABLE",
            "Authenticated account is unavailable.",
        )

    return user, payload


def get_current_user(auth_ctx: tuple[User, dict] = Depends(get_auth_context)) -> User:
    return auth_ctx[0]


def require_roles(*allowed_roles: UserRole):
    allowed_values = {role.value for role in allowed_roles}

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise AppError(
                status.HTTP_403_FORBIDDEN,
                "FORBIDDEN",
                "You do not have permission to perform this action.",
            )
        return current_user

    return _checker
