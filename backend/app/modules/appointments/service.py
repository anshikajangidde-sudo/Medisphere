from datetime import datetime

from fastapi import status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.enums import AppointmentStatus, AvailabilityStatus, UserRole
from app.core.responses import AppError
from app.core.time import ensure_utc
from app.modules.appointments.models import Appointment
from app.modules.appointments.schemas import AppointmentCreate, AppointmentOut, AppointmentUpdate
from app.modules.audit.service import record_audit_event
from app.modules.patients.models import Patient
from app.modules.providers.models import Department, Provider, ProviderAvailability, Speciality
from app.modules.users.models import User

ACTIVE_BOOKING_STATUSES = {
    AppointmentStatus.REQUESTED.value,
    AppointmentStatus.CONFIRMED.value,
    AppointmentStatus.CHECKED_IN.value,
}

ALLOWED_TRANSITIONS: dict[AppointmentStatus, set[AppointmentStatus]] = {
    AppointmentStatus.REQUESTED: {AppointmentStatus.CONFIRMED, AppointmentStatus.CANCELLED},
    AppointmentStatus.CONFIRMED: {
        AppointmentStatus.CHECKED_IN,
        AppointmentStatus.COMPLETED,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    },
    AppointmentStatus.CHECKED_IN: {
        AppointmentStatus.COMPLETED,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    },
    AppointmentStatus.COMPLETED: set(),
    AppointmentStatus.CANCELLED: set(),
    AppointmentStatus.NO_SHOW: set(),
}


def serialize_appointment(db: Session, appt: Appointment) -> dict:
    patient = db.get(Patient, appt.patient_id)
    provider = db.get(Provider, appt.provider_id)
    speciality = db.get(Speciality, appt.speciality_id)
    department = db.get(Department, provider.department_id) if provider else None
    return AppointmentOut(
        id=appt.id,
        patient_id=appt.patient_id,
        patient_name=patient.display_name if patient else "Unknown",
        provider_id=appt.provider_id,
        provider_name=provider.display_name if provider else "Unknown",
        speciality_id=appt.speciality_id,
        speciality_name=speciality.name if speciality else "Unknown",
        department_name=department.name if department else "Unknown",
        start_at=ensure_utc(appt.start_at),
        end_at=ensure_utc(appt.end_at),
        status=AppointmentStatus(appt.status),
        reason=appt.reason,
        created_at=ensure_utc(appt.created_at),
        updated_at=ensure_utc(appt.updated_at),
    ).model_dump(mode="json")


def _provider_has_available_window(
    db: Session,
    provider_id: str,
    start_at: datetime,
    end_at: datetime,
) -> bool:
    windows = db.scalars(
        select(ProviderAvailability).where(
            and_(
                ProviderAvailability.provider_id == provider_id,
                ProviderAvailability.status == AvailabilityStatus.AVAILABLE.value,
            )
        )
    ).all()
    for win in windows:
        if ensure_utc(win.start_at) <= start_at and ensure_utc(win.end_at) >= end_at:
            return True
    return False


def _has_conflicting_appointment(
    db: Session,
    provider_id: str,
    start_at: datetime,
    end_at: datetime,
    *,
    exclude_appointment_id: str | None = None,
) -> bool:
    stmt = select(Appointment).where(
        and_(
            Appointment.provider_id == provider_id,
            Appointment.status.in_(ACTIVE_BOOKING_STATUSES),
            Appointment.start_at < end_at,
            Appointment.end_at > start_at,
        )
    )
    if exclude_appointment_id:
        stmt = stmt.where(Appointment.id != exclude_appointment_id)
    return db.scalar(stmt) is not None


def _check_patient_appointment_permission(
    db: Session,
    current_user: User,
    patient_id: str,
    *,
    require_manage: bool,
) -> None:
    role = UserRole(current_user.role)
    if role in {UserRole.RECEPTION, UserRole.ADMIN}:
        return
    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if own_patient and own_patient.id == patient_id:
            return
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Patients can only manage their own appointments.")
    if role == UserRole.FAMILY:
        try:
            from app.modules.family_access.service import has_active_family_grant

            needed = "manage_appointments" if require_manage else "view_appointments"
            if has_active_family_grant(db, current_user.id, patient_id, needed):
                return
        except ImportError:
            pass
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "No active family grant permits this appointment action.",
        )
    if not require_manage and role in {UserRole.DOCTOR, UserRole.NURSE, UserRole.RESOURCE_MANAGER}:
        return
    raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You do not have permission for this appointment action.")


def list_appointments(
    db: Session,
    current_user: User,
    *,
    patient_id: str | None = None,
    provider_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict], int]:
    role = UserRole(current_user.role)
    stmt = select(Appointment)

    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if not own_patient:
            return [], 0
        stmt = stmt.where(Appointment.patient_id == own_patient.id)
    elif role == UserRole.FAMILY:
        try:
            from app.modules.family_access.service import get_granted_patient_ids

            granted_ids = get_granted_patient_ids(db, current_user.id, "view_appointments")
        except ImportError:
            granted_ids = set()
        if not granted_ids:
            return [], 0
        stmt = stmt.where(Appointment.patient_id.in_(granted_ids))
    elif role == UserRole.DOCTOR:
        prov = db.scalar(select(Provider).where(Provider.user_id == current_user.id))
        if not prov:
            return [], 0
        stmt = stmt.where(Appointment.provider_id == prov.id)

    if patient_id:
        stmt = stmt.where(Appointment.patient_id == patient_id)
    if provider_id:
        stmt = stmt.where(Appointment.provider_id == provider_id)

    rows = db.scalars(stmt.order_by(Appointment.start_at.asc())).all()
    total = len(rows)
    return [serialize_appointment(db, row) for row in rows[offset : offset + limit]], total


def get_appointment_detail(db: Session, current_user: User, appointment_id: str) -> dict:
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Appointment not found.")

    role = UserRole(current_user.role)
    if role == UserRole.DOCTOR:
        prov = db.scalar(select(Provider).where(Provider.user_id == current_user.id))
        if not prov or appt.provider_id != prov.id:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Not assigned to this appointment.")
    else:
        _check_patient_appointment_permission(db, current_user, appt.patient_id, require_manage=False)

    return serialize_appointment(db, appt)


def create_appointment(db: Session, current_user: User, payload: AppointmentCreate) -> dict:
    patient = db.get(Patient, payload.patient_id)
    if not patient:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Patient not found.")

    _check_patient_appointment_permission(db, current_user, payload.patient_id, require_manage=True)

    provider = db.get(Provider, payload.provider_id)
    if not provider or not provider.is_active:
        raise AppError(status.HTTP_400_BAD_REQUEST, "PROVIDER_UNAVAILABLE", "Selected provider is unavailable.")
    if provider.speciality_id != payload.speciality_id:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "SPECIALITY_MISMATCH",
            "Selected provider does not match the requested speciality.",
        )

    start_at = ensure_utc(payload.start_at)
    end_at = ensure_utc(payload.end_at)

    if not _provider_has_available_window(db, provider.id, start_at, end_at):
        raise AppError(
            status.HTTP_409_CONFLICT,
            "SLOT_OUTSIDE_AVAILABILITY",
            "The requested slot is outside the provider's available schedule.",
        )

    if _has_conflicting_appointment(db, provider.id, start_at, end_at):
        raise AppError(
            status.HTTP_409_CONFLICT,
            "SLOT_CONFLICT",
            "This time slot is already booked for the selected provider.",
        )

    appt = Appointment(
        patient_id=patient.id,
        provider_id=provider.id,
        speciality_id=payload.speciality_id,
        start_at=start_at,
        end_at=end_at,
        status=AppointmentStatus.CONFIRMED.value,
        reason=payload.reason.strip() if payload.reason else None,
        created_by=current_user.id,
    )
    db.add(appt)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="appointment.created",
        entity_type="appointment",
        entity_id=appt.id,
        metadata={"patient_id": appt.patient_id, "provider_id": appt.provider_id},
    )
    db.commit()
    db.refresh(appt)
    return serialize_appointment(db, appt)


def update_appointment(
    db: Session,
    current_user: User,
    appointment_id: str,
    payload: AppointmentUpdate,
) -> dict:
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Appointment not found.")

    role = UserRole(current_user.role)
    if role == UserRole.DOCTOR:
        prov = db.scalar(select(Provider).where(Provider.user_id == current_user.id))
        if not prov or appt.provider_id != prov.id:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Doctors may only update own appointments.")
    elif role == UserRole.NURSE:
        pass
    else:
        _check_patient_appointment_permission(db, current_user, appt.patient_id, require_manage=True)

    current_status = AppointmentStatus(appt.status)
    if payload.status and payload.status != current_status:
        if payload.status not in ALLOWED_TRANSITIONS[current_status]:
            raise AppError(
                status.HTTP_400_BAD_REQUEST,
                "INVALID_STATUS_TRANSITION",
                f"Cannot transition appointment from {current_status.value} to {payload.status.value}.",
            )
        appt.status = payload.status.value

    if payload.start_at and payload.end_at:
        if current_status in {AppointmentStatus.COMPLETED, AppointmentStatus.CANCELLED, AppointmentStatus.NO_SHOW}:
            raise AppError(
                status.HTTP_400_BAD_REQUEST,
                "CANNOT_RESCHEDULE",
                "Completed or closed appointments cannot be rescheduled.",
            )
        new_start = ensure_utc(payload.start_at)
        new_end = ensure_utc(payload.end_at)
        if not _provider_has_available_window(db, appt.provider_id, new_start, new_end):
            raise AppError(
                status.HTTP_409_CONFLICT,
                "SLOT_OUTSIDE_AVAILABILITY",
                "The requested reschedule slot is outside the provider's available schedule.",
            )
        if _has_conflicting_appointment(
            db, appt.provider_id, new_start, new_end, exclude_appointment_id=appt.id
        ):
            raise AppError(
                status.HTTP_409_CONFLICT,
                "SLOT_CONFLICT",
                "The requested reschedule slot conflicts with another booking.",
            )
        appt.start_at = new_start
        appt.end_at = new_end

    if payload.reason is not None:
        appt.reason = payload.reason.strip() or None

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="appointment.updated",
        entity_type="appointment",
        entity_id=appt.id,
        metadata={"status": appt.status},
    )
    db.commit()
    db.refresh(appt)
    return serialize_appointment(db, appt)


def cancel_appointment(db: Session, current_user: User, appointment_id: str) -> dict:
    return update_appointment(
        db,
        current_user,
        appointment_id,
        AppointmentUpdate(status=AppointmentStatus.CANCELLED),
    )
