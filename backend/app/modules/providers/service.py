from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import AvailabilityStatus, UserRole
from app.core.responses import AppError
from app.core.time import ensure_utc
from app.modules.audit.service import record_audit_event
from app.modules.providers.models import Department, Provider, ProviderAvailability, Speciality
from app.modules.providers.schemas import (
    AvailabilityWindowCreate,
    AvailabilityWindowOut,
    DepartmentOut,
    ProviderOut,
    SpecialityOut,
)
from app.modules.users.models import User


def list_specialities(db: Session) -> list[dict]:
    rows = db.scalars(select(Speciality).order_by(Speciality.name.asc())).all()
    return [
        SpecialityOut(id=row.id, name=row.name, description=row.description).model_dump(mode="json")
        for row in rows
    ]


def list_departments(db: Session) -> list[dict]:
    rows = db.scalars(select(Department).order_by(Department.name.asc())).all()
    return [
        DepartmentOut(id=row.id, name=row.name, code=row.code, description=row.description).model_dump(mode="json")
        for row in rows
    ]


def _serialize_provider(db: Session, provider: Provider, include_availability: bool = True) -> dict:
    speciality = db.get(Speciality, provider.speciality_id)
    department = db.get(Department, provider.department_id)
    windows: list[AvailabilityWindowOut] = []
    if include_availability:
        avail_rows = db.scalars(
            select(ProviderAvailability)
            .where(ProviderAvailability.provider_id == provider.id)
            .order_by(ProviderAvailability.start_at.asc())
        ).all()
        windows = [
            AvailabilityWindowOut(
                id=w.id,
                provider_id=w.provider_id,
                start_at=ensure_utc(w.start_at),
                end_at=ensure_utc(w.end_at),
                status=AvailabilityStatus(w.status),
            )
            for w in avail_rows
        ]
    return ProviderOut(
        id=provider.id,
        user_id=provider.user_id,
        display_name=provider.display_name,
        speciality_id=provider.speciality_id,
        speciality_name=speciality.name if speciality else "Unknown",
        department_id=provider.department_id,
        department_name=department.name if department else "Unknown",
        location=provider.location,
        languages=provider.languages or [],
        is_active=provider.is_active,
        availability=windows,
    ).model_dump(mode="json")


def search_providers(
    db: Session,
    *,
    speciality_id: str | None = None,
    active_only: bool = True,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict], int]:
    stmt = select(Provider)
    if speciality_id:
        stmt = stmt.where(Provider.speciality_id == speciality_id)
    if active_only:
        stmt = stmt.where(Provider.is_active.is_(True))
    if query:
        stmt = stmt.where(Provider.display_name.ilike(f"%{query.strip()}%"))

    rows = db.scalars(stmt.order_by(Provider.display_name.asc())).all()
    total = len(rows)
    items = [_serialize_provider(db, p) for p in rows[offset : offset + limit]]
    return items, total


def get_provider_detail(db: Session, provider_id: str) -> dict:
    provider = db.get(Provider, provider_id)
    if not provider:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Provider not found.")
    return _serialize_provider(db, provider, include_availability=True)


def add_provider_availability(
    db: Session,
    current_user: User,
    provider_id: str,
    payload: AvailabilityWindowCreate,
) -> dict:
    provider = db.get(Provider, provider_id)
    if not provider:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Provider not found.")

    role = UserRole(current_user.role)
    is_self_doctor = role == UserRole.DOCTOR and provider.user_id == current_user.id
    if not (is_self_doctor or role in {UserRole.RECEPTION, UserRole.ADMIN}):
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "You do not have permission to update this provider's availability.",
        )

    window = ProviderAvailability(
        provider_id=provider.id,
        start_at=ensure_utc(payload.start_at),
        end_at=ensure_utc(payload.end_at),
        status=payload.status.value,
        created_by=current_user.id,
    )
    db.add(window)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="provider.availability_added",
        entity_type="provider",
        entity_id=provider.id,
        metadata={"window_id": window.id, "status": window.status},
    )
    db.commit()
    db.refresh(window)
    return AvailabilityWindowOut(
        id=window.id,
        provider_id=window.provider_id,
        start_at=ensure_utc(window.start_at),
        end_at=ensure_utc(window.end_at),
        status=AvailabilityStatus(window.status),
    ).model_dump(mode="json")
