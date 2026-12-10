from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import UserRole
from app.core.responses import AppError, success_response
from app.core.security import hash_password
from app.core.time import ensure_utc
from app.modules.audit.service import record_audit_event
from app.modules.auth.dependencies import require_roles
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserOut, UserRoleUpdate

router = APIRouter(prefix="/users", tags=["users"])


def _serialize_user(user: User) -> dict:
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=UserRole(user.role),
        is_active=user.is_active,
        created_at=ensure_utc(user.created_at),
        updated_at=ensure_utc(user.updated_at),
    ).model_dump(mode="json")


@router.get("")
def list_users(
    role: UserRole | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    stmt = select(User)
    count_stmt = select(func.count(User.id))
    if role is not None:
        stmt = stmt.where(User.role == role.value)
        count_stmt = count_stmt.where(User.role == role.value)

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(stmt.order_by(User.display_name.asc()).offset(offset).limit(limit)).all()
    return success_response(
        [_serialize_user(u) for u in rows],
        meta={"total": total, "limit": limit, "offset": offset},
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise AppError(status.HTTP_409_CONFLICT, "EMAIL_EXISTS", "A user with this email already exists.")

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip(),
        role=payload.role.value,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        metadata={"role": user.role},
    )
    db.commit()
    db.refresh(user)
    return success_response(_serialize_user(user))


@router.patch("/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    user = db.get(User, user_id)
    if not user:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "User not found.")

    old_role = user.role
    user.role = payload.role.value
    if payload.is_active is not None:
        user.is_active = payload.is_active

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="user.role_updated",
        entity_type="user",
        entity_id=user.id,
        metadata={"old_role": old_role, "new_role": user.role, "is_active": user.is_active},
    )
    db.commit()
    db.refresh(user)
    return success_response(_serialize_user(user))
