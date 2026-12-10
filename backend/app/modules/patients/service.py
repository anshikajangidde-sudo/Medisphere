from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import UserRole
from app.core.responses import AppError
from app.core.time import ensure_utc
from app.modules.audit.service import record_audit_event
from app.modules.patients.models import Patient
from app.modules.patients.schemas import PatientCreate, PatientOut
from app.modules.users.models import User


def serialize_patient(patient: Patient, *, limited: bool = False) -> dict:
    """Serialize patient record; admin/limited views omit extra personal contact info."""
    return PatientOut(
        id=patient.id,
        user_id=patient.user_id,
        patient_reference=patient.patient_reference,
        display_name=patient.display_name,
        date_of_birth=None if limited else patient.date_of_birth,
        contact_details=None if limited else patient.contact_details,
        created_at=ensure_utc(patient.created_at),
        updated_at=ensure_utc(patient.updated_at),
    ).model_dump(mode="json")


def list_permitted_patients(db: Session, current_user: User, limit: int, offset: int) -> tuple[list[dict], int]:
    role = UserRole(current_user.role)
    if role == UserRole.RESOURCE_MANAGER:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Resource managers cannot access patient records.",
        )

    if role in {UserRole.RECEPTION, UserRole.ADMIN}:
        rows = db.scalars(select(Patient).order_by(Patient.display_name.asc())).all()
        limited = role == UserRole.ADMIN
        total = len(rows)
        return [serialize_patient(p, limited=limited) for p in rows[offset : offset + limit]], total

    if role == UserRole.PATIENT:
        patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if not patient:
            return [], 0
        return [serialize_patient(patient)], 1

    # Doctor, Nurse, Family: resolved against assigned/granted relationships as modules are added.
    # For now, return only records explicitly accessible via helper.
    accessible_ids = get_assigned_or_granted_patient_ids(db, current_user)
    if not accessible_ids:
        return [], 0
    rows = db.scalars(
        select(Patient).where(Patient.id.in_(accessible_ids)).order_by(Patient.display_name.asc())
    ).all()
    total = len(rows)
    return [serialize_patient(p) for p in rows[offset : offset + limit]], total


def get_assigned_or_granted_patient_ids(db: Session, current_user: User) -> set[str]:
    """Collect patient IDs the user is allowed to view via clinical assignment or active family grant."""
    role = UserRole(current_user.role)
    ids: set[str] = set()

    if role == UserRole.PATIENT:
        patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if patient:
            ids.add(patient.id)
        return ids

    if role == UserRole.DOCTOR:
        from app.modules.appointments.models import Appointment
        from app.modules.providers.models import Provider
        from app.modules.queue.models import QueueEntry

        prov = db.scalar(select(Provider).where(Provider.user_id == current_user.id))
        if prov:
            appt_patient_ids = db.scalars(
                select(Appointment.patient_id).where(Appointment.provider_id == prov.id)
            ).all()
            queue_patient_ids = db.scalars(
                select(QueueEntry.patient_id).where(QueueEntry.provider_id == prov.id)
            ).all()
            ids.update(appt_patient_ids)
            ids.update(queue_patient_ids)
        return ids

    if role == UserRole.NURSE:
        from app.modules.appointments.models import Appointment

        appt_patient_ids = db.scalars(select(Appointment.patient_id)).all()
        ids.update(appt_patient_ids)
        return ids

    if role == UserRole.FAMILY:
        try:
            from app.modules.family_access.service import get_granted_patient_ids

            ids.update(get_granted_patient_ids(db, current_user.id, "view_appointments"))
        except ImportError:
            pass
        return ids

    return ids


def assert_can_view_patient(db: Session, current_user: User, patient_id: str) -> Patient:
    patient = db.get(Patient, patient_id)
    if not patient:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Patient not found.")

    role = UserRole(current_user.role)
    if role == UserRole.RESOURCE_MANAGER:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Access to patient records is forbidden.")
    if role in {UserRole.RECEPTION, UserRole.ADMIN}:
        return patient
    if role == UserRole.PATIENT and patient.user_id == current_user.id:
        return patient
    if patient.id in get_assigned_or_granted_patient_ids(db, current_user):
        return patient

    raise AppError(
        status.HTTP_403_FORBIDDEN,
        "FORBIDDEN",
        "You do not have permission to access this patient record.",
    )


def create_patient_record(db: Session, current_user: User, payload: PatientCreate) -> dict:
    role = UserRole(current_user.role)
    if role not in {UserRole.RECEPTION, UserRole.ADMIN}:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Only reception or admin users can create patient records.",
        )

    existing = db.scalar(select(Patient).where(Patient.patient_reference == payload.patient_reference.strip()))
    if existing:
        raise AppError(status.HTTP_409_CONFLICT, "PATIENT_REFERENCE_EXISTS", "Patient reference already exists.")

    if payload.user_id:
        linked_user = db.get(User, payload.user_id)
        if not linked_user:
            raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Linked user not found.")
        already_linked = db.scalar(select(Patient).where(Patient.user_id == payload.user_id))
        if already_linked:
            raise AppError(status.HTTP_409_CONFLICT, "USER_ALREADY_LINKED", "User is already linked to a patient.")

    patient = Patient(
        patient_reference=payload.patient_reference.strip(),
        display_name=payload.display_name.strip(),
        date_of_birth=payload.date_of_birth,
        contact_details=payload.contact_details.strip() if payload.contact_details else None,
        user_id=payload.user_id,
    )
    db.add(patient)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="patient.created",
        entity_type="patient",
        entity_id=patient.id,
        metadata={"patient_reference": patient.patient_reference},
    )
    db.commit()
    db.refresh(patient)
    return serialize_patient(patient)
