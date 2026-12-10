from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import UserRole
from app.core.responses import AppError
from app.core.security import hash_password
from app.core.time import ensure_utc, utc_now
from app.modules.audit.service import record_audit_event
from app.modules.family_access.models import FamilyAccessGrant
from app.modules.family_access.schemas import (
    FamilyGrantCreate,
    FamilyGrantOut,
    FamilyGrantUpdate,
    FamilyMemberOptionOut,
    GrantedPatientOut,
)
from app.modules.patients.models import Patient
from app.modules.users.models import User


def _is_grant_active(grant: FamilyAccessGrant) -> bool:
    now = utc_now()
    if grant.revoked_at is not None:
        return False
    if grant.expires_at is not None and ensure_utc(grant.expires_at) <= now:
        return False
    return True


def _grant_status(grant: FamilyAccessGrant) -> str:
    if grant.revoked_at is not None:
        return "Revoked"
    if grant.expires_at is not None and ensure_utc(grant.expires_at) <= utc_now():
        return "Expired"
    return "Active"


def get_granted_patient_ids(db: Session, family_user_id: str, required_permission: str) -> set[str]:
    grants = db.scalars(select(FamilyAccessGrant).where(FamilyAccessGrant.family_user_id == family_user_id)).all()
    ids: set[str] = set()
    for grant in grants:
        if _is_grant_active(grant) and required_permission in (grant.permissions or []):
            ids.add(grant.patient_id)
    return ids


def has_active_family_grant(
    db: Session,
    family_user_id: str,
    patient_id: str,
    required_permission: str,
) -> bool:
    return patient_id in get_granted_patient_ids(db, family_user_id, required_permission)


def _serialize_grant(db: Session, grant: FamilyAccessGrant) -> dict:
    patient = db.get(Patient, grant.patient_id)
    family_user = db.get(User, grant.family_user_id)
    return FamilyGrantOut(
        id=grant.id,
        patient_id=grant.patient_id,
        patient_name=patient.display_name if patient else "Unknown",
        family_user_id=grant.family_user_id,
        family_user_name=family_user.display_name if family_user else "Unknown",
        family_user_email=family_user.email if family_user else "unknown",
        granted_by_user_id=grant.granted_by_user_id,
        relationship_label=grant.relationship_label,
        permissions=grant.permissions or [],
        status=_grant_status(grant),
        granted_at=ensure_utc(grant.granted_at),
        expires_at=ensure_utc(grant.expires_at),
        revoked_at=ensure_utc(grant.revoked_at),
    ).model_dump(mode="json")


def list_family_member_options(db: Session, current_user: User) -> list[dict]:
    if UserRole(current_user.role) not in {UserRole.PATIENT, UserRole.RECEPTION, UserRole.ADMIN}:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot list family member accounts.")

    users = db.scalars(
        select(User)
        .where(User.role == UserRole.FAMILY.value, User.is_active.is_(True))
        .order_by(User.display_name.asc())
    ).all()
    return [
        FamilyMemberOptionOut(id=u.id, display_name=u.display_name, email=u.email).model_dump(mode="json")
        for u in users
    ]


def list_family_patients(db: Session, current_user: User) -> list[dict]:
    if UserRole(current_user.role) != UserRole.FAMILY:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Only family accounts can list granted patients.")

    grants = db.scalars(select(FamilyAccessGrant).where(FamilyAccessGrant.family_user_id == current_user.id)).all()

    by_patient: dict[str, GrantedPatientOut] = {}
    for grant in grants:
        if not _is_grant_active(grant):
            continue
        patient = db.get(Patient, grant.patient_id)
        if not patient:
            continue
        existing = by_patient.get(patient.id)
        merged_perms = sorted(set((existing.permissions if existing else []) + (grant.permissions or [])))
        by_patient[patient.id] = GrantedPatientOut(
            patient_id=patient.id,
            patient_reference=patient.patient_reference,
            display_name=patient.display_name,
            relationship_label=grant.relationship_label or (existing.relationship_label if existing else None),
            permissions=merged_perms,
            expires_at=ensure_utc(grant.expires_at),
        )
    return [item.model_dump(mode="json") for item in by_patient.values()]


def list_access_grants(db: Session, current_user: User) -> list[dict]:
    role = UserRole(current_user.role)
    if role in {UserRole.DOCTOR, UserRole.NURSE, UserRole.RESOURCE_MANAGER}:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot view family access grants.")

    stmt = select(FamilyAccessGrant)
    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if not own_patient:
            return []
        stmt = stmt.where(FamilyAccessGrant.patient_id == own_patient.id)
    elif role == UserRole.FAMILY:
        stmt = stmt.where(FamilyAccessGrant.family_user_id == current_user.id)

    rows = db.scalars(stmt.order_by(FamilyAccessGrant.granted_at.desc())).all()
    return [_serialize_grant(db, row) for row in rows]


def create_access_grant(db: Session, current_user: User, payload: FamilyGrantCreate) -> dict:
    role = UserRole(current_user.role)
    if role not in {UserRole.PATIENT, UserRole.RECEPTION, UserRole.ADMIN}:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Only patients or authorised staff may grant family access.",
        )

    patient = db.get(Patient, payload.patient_id)
    if not patient:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Patient not found.")

    if role == UserRole.PATIENT and patient.user_id != current_user.id:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Patients may only grant family access for their own record.",
        )

    if payload.family_user_id:
        family_user = db.get(User, payload.family_user_id)
        if not family_user or not family_user.is_active:
            raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Family user account not found.")
    else:
        normalized_email = payload.family_email.lower().strip()
        family_user = db.scalar(select(User).where(User.email == normalized_email))
        if family_user is None:
            if not payload.family_name or not payload.family_password:
                raise AppError(
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                    "FAMILY_ACCOUNT_DETAILS_REQUIRED",
                    "Provide full name and password (min 8 chars) to register a new family member account.",
                )
            family_user = User(
                email=normalized_email,
                password_hash=hash_password(payload.family_password),
                display_name=payload.family_name.strip(),
                role=UserRole.FAMILY.value,
                is_active=True,
            )
            db.add(family_user)
            db.flush()
            record_audit_event(
                db,
                actor_user_id=current_user.id,
                action="user.family_member_registered",
                entity_type="user",
                entity_id=family_user.id,
                metadata={"role": UserRole.FAMILY.value},
            )
        elif not family_user.is_active:
            raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Family user account is inactive.")

    if UserRole(family_user.role) != UserRole.FAMILY:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_FAMILY_USER",
            "Target user must hold the family role.",
        )

    grant = FamilyAccessGrant(
        patient_id=patient.id,
        family_user_id=family_user.id,
        granted_by_user_id=current_user.id,
        relationship_label=payload.relationship_label.strip() if payload.relationship_label else None,
        permissions=sorted(set(payload.permissions)),
        granted_at=utc_now(),
        expires_at=ensure_utc(payload.expires_at),
    )
    db.add(grant)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="family_grant.created",
        entity_type="family_access_grant",
        entity_id=grant.id,
        metadata={
            "patient_id": patient.id,
            "family_user_id": family_user.id,
            "permissions": grant.permissions,
        },
    )
    db.commit()
    db.refresh(grant)
    return _serialize_grant(db, grant)


def update_access_grant(
    db: Session,
    current_user: User,
    grant_id: str,
    payload: FamilyGrantUpdate,
) -> dict:
    role = UserRole(current_user.role)
    if role not in {UserRole.PATIENT, UserRole.RECEPTION, UserRole.ADMIN}:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Only patients or authorised staff may edit family access grants.",
        )

    grant = db.get(FamilyAccessGrant, grant_id)
    if not grant:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Family access grant not found.")

    if role == UserRole.PATIENT:
        patient = db.get(Patient, grant.patient_id)
        if not patient or patient.user_id != current_user.id:
            raise AppError(
                status.HTTP_403_FORBIDDEN,
                "FORBIDDEN",
                "Patients may only edit grants for their own record.",
            )

    if grant.revoked_at is not None:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "GRANT_REVOKED",
            "Revoked grants cannot be edited. Create a new grant instead.",
        )

    if payload.permissions is not None:
        grant.permissions = sorted(set(payload.permissions))
    if payload.relationship_label is not None:
        grant.relationship_label = payload.relationship_label.strip() or None
    if payload.clear_expiry:
        grant.expires_at = None
    elif payload.expires_at is not None:
        grant.expires_at = ensure_utc(payload.expires_at)
    if payload.family_name is not None:
        family_user = db.get(User, grant.family_user_id)
        if family_user and UserRole(family_user.role) == UserRole.FAMILY:
            family_user.display_name = payload.family_name.strip()

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="family_grant.updated",
        entity_type="family_access_grant",
        entity_id=grant.id,
        metadata={
            "permissions": grant.permissions,
            "relationship_label": grant.relationship_label,
        },
    )
    db.commit()
    db.refresh(grant)
    return _serialize_grant(db, grant)


def revoke_access_grant(db: Session, current_user: User, grant_id: str) -> dict:
    role = UserRole(current_user.role)
    if role not in {UserRole.PATIENT, UserRole.RECEPTION, UserRole.ADMIN}:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Only patients or authorised staff may revoke family access.",
        )

    grant = db.get(FamilyAccessGrant, grant_id)
    if not grant:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Family access grant not found.")

    if role == UserRole.PATIENT:
        patient = db.get(Patient, grant.patient_id)
        if not patient or patient.user_id != current_user.id:
            raise AppError(
                status.HTTP_403_FORBIDDEN,
                "FORBIDDEN",
                "Patients may only revoke grants for their own record.",
            )

    if grant.revoked_at is None:
        grant.revoked_at = utc_now()
        record_audit_event(
            db,
            actor_user_id=current_user.id,
            action="family_grant.revoked",
            entity_type="family_access_grant",
            entity_id=grant.id,
            metadata={"patient_id": grant.patient_id, "family_user_id": grant.family_user_id},
        )
        db.commit()
        db.refresh(grant)

    return _serialize_grant(db, grant)
