from datetime import datetime, timezone
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.enums import UserRole
from app.core.responses import AppError
from app.core.security import create_access_token, verify_password
from app.core.time import utc_now
from app.modules.audit.service import record_audit_event
from app.modules.auth.schemas import AuthUserProfile
from app.modules.patients.models import Patient
from app.modules.providers.models import Provider
from app.modules.users.models import RevokedToken, User


def build_auth_profile(db: Session, user: User) -> AuthUserProfile:
    patient = db.scalar(select(Patient).where(Patient.user_id == user.id))
    provider = db.scalar(select(Provider).where(Provider.user_id == user.id))
    return AuthUserProfile(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=UserRole(user.role),
        is_active=user.is_active,
        patient_id=patient.id if patient else None,
        provider_id=provider.id if provider else None,
    )


def authenticate_user(db: Session, email: str, password: str) -> tuple[str, int, AuthUserProfile]:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user or not verify_password(password, user.password_hash):
        raise AppError(
            status.HTTP_401_UNAUTHORIZED,
            "INVALID_CREDENTIALS",
            "Invalid email or password.",
        )
    if not user.is_active:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "ACCOUNT_INACTIVE",
            "This user account is inactive.",
        )

    token, _jti, expires_in = create_access_token(user.id, user.role)
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
        metadata={"role": user.role},
    )
    db.commit()
    return token, expires_in, build_auth_profile(db, user)


def revoke_token(db: Session, jti: str, exp_ts: int, user_id: str) -> None:
    if not db.get(RevokedToken, jti):
        db.add(
            RevokedToken(
                jti=jti,
                revoked_at=utc_now(),
                expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
            )
        )
    record_audit_event(
        db,
        actor_user_id=user_id,
        action="auth.logout",
        entity_type="user",
        entity_id=user_id,
    )
    db.commit()
