from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.responses import AppError, success_response
from app.core.security import auth_rate_limiter
from app.modules.auth.dependencies import get_auth_context, get_current_user
from app.modules.auth.schemas import LoginRequest, LoginResponse
from app.modules.auth.service import authenticate_user, build_auth_profile, revoke_token
from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    client_host = request.client.host if request.client else "unknown"
    rate_key = f"login:{client_host}"
    if not auth_rate_limiter.check_and_record(
        rate_key,
        max_attempts=settings.auth_rate_limit_attempts,
        window_seconds=settings.auth_rate_limit_window_seconds,
    ):
        raise AppError(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "RATE_LIMITED",
            "Too many login attempts. Please wait and try again.",
        )

    token, expires_in, profile = authenticate_user(db, payload.email, payload.password)
    data = LoginResponse(
        access_token=token,
        expires_in=expires_in,
        user=profile,
    ).model_dump(mode="json")
    return success_response(data)


@router.post("/logout")
def logout(
    auth_ctx: tuple[User, dict] = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    user, payload = auth_ctx
    revoke_token(db, payload["jti"], int(payload["exp"]), user.id)
    return success_response({"logged_out": True})


@router.get("/me")
def me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = build_auth_profile(db, current_user)
    return success_response(profile.model_dump(mode="json"))
