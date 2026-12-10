from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import AvailabilityStatus, ResourceStatus, ResourceType, UserRole
from app.core.responses import AppError
from app.core.time import ensure_utc, utc_now
from app.modules.audit.service import record_audit_event
from app.modules.providers.models import Department
from app.modules.resources.models import Resource, StaffAvailability
from app.modules.resources.schemas import (
    ResourceCreate,
    ResourceOut,
    ResourceUpdate,
    StaffAvailabilityOut,
)
from app.modules.users.models import User

RESOURCE_READ_ROLES = {
    UserRole.DOCTOR,
    UserRole.NURSE,
    UserRole.RECEPTION,
    UserRole.RESOURCE_MANAGER,
    UserRole.ADMIN,
}


def _serialize_resource(db: Session, res: Resource) -> dict:
    dept = db.get(Department, res.department_id)
    return ResourceOut(
        id=res.id,
        resource_type=ResourceType(res.resource_type),
        name_or_code=res.name_or_code,
        department_id=res.department_id,
        department_name=dept.name if dept else "Unknown",
        status=ResourceStatus(res.status),
        location=res.location,
        last_updated_at=ensure_utc(res.last_updated_at),
    ).model_dump(mode="json")


def list_resources(
    db: Session,
    current_user: User,
    *,
    resource_type: ResourceType | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict], int]:
    if UserRole(current_user.role) not in RESOURCE_READ_ROLES:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot view hospital resources.")

    stmt = select(Resource)
    if resource_type:
        stmt = stmt.where(Resource.resource_type == resource_type.value)

    rows = db.scalars(stmt.order_by(Resource.name_or_code.asc())).all()
    total = len(rows)
    return [_serialize_resource(db, r) for r in rows[offset : offset + limit]], total


def create_resource(db: Session, current_user: User, payload: ResourceCreate) -> dict:
    if UserRole(current_user.role) not in {UserRole.RESOURCE_MANAGER, UserRole.ADMIN}:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Only resource managers or admins can create resources.")

    dept = db.get(Department, payload.department_id)
    if not dept:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Department not found.")

    existing = db.scalar(select(Resource).where(Resource.name_or_code == payload.name_or_code.strip()))
    if existing:
        raise AppError(status.HTTP_409_CONFLICT, "RESOURCE_EXISTS", "Resource code already exists.")

    res = Resource(
        resource_type=payload.resource_type.value,
        name_or_code=payload.name_or_code.strip(),
        department_id=dept.id,
        status=payload.status.value,
        location=payload.location.strip(),
        last_updated_at=utc_now(),
    )
    db.add(res)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="resource.created",
        entity_type="resource",
        entity_id=res.id,
        metadata={"name_or_code": res.name_or_code, "status": res.status},
    )
    db.commit()
    db.refresh(res)
    return _serialize_resource(db, res)


def update_resource(db: Session, current_user: User, resource_id: str, payload: ResourceUpdate) -> dict:
    if UserRole(current_user.role) not in {UserRole.RESOURCE_MANAGER, UserRole.ADMIN, UserRole.NURSE}:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You do not have permission to update resources.")

    res = db.get(Resource, resource_id)
    if not res:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Resource not found.")

    old_status = res.status
    res.status = payload.status.value
    if payload.location is not None:
        res.location = payload.location.strip()
    res.last_updated_at = utc_now()

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="resource.status_updated",
        entity_type="resource",
        entity_id=res.id,
        metadata={"old_status": old_status, "new_status": res.status},
    )
    db.commit()
    db.refresh(res)
    return _serialize_resource(db, res)


def list_staff_availability(db: Session, current_user: User) -> list[dict]:
    if UserRole(current_user.role) not in RESOURCE_READ_ROLES:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot view staff availability.")

    rows = db.scalars(select(StaffAvailability).order_by(StaffAvailability.start_at.asc())).all()
    results = []
    for row in rows:
        staff_user = db.get(User, row.user_id)
        dept = db.get(Department, row.department_id)
        results.append(
            StaffAvailabilityOut(
                id=row.id,
                user_id=row.user_id,
                staff_name=staff_user.display_name if staff_user else "Unknown",
                staff_role=staff_user.role if staff_user else "unknown",
                department_id=row.department_id,
                department_name=dept.name if dept else "Unknown",
                start_at=ensure_utc(row.start_at),
                end_at=ensure_utc(row.end_at),
                availability_status=AvailabilityStatus(row.availability_status),
            ).model_dump(mode="json")
        )
    return results
