from datetime import timedelta

from fastapi import status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import AppointmentStatus, QueueStatus, UserRole
from app.core.responses import AppError
from app.core.time import ensure_utc, utc_now
from app.modules.appointments.models import Appointment
from app.modules.audit.service import record_audit_event
from app.modules.patients.models import Patient
from app.modules.providers.models import Provider
from app.modules.queue.models import QueueEntry, QueueEstimate
from app.modules.queue.schemas import QueueCheckInRequest, QueueEntryOut, QueueEstimateOut, QueueStatusUpdate
from app.modules.users.models import User

ACTIVE_QUEUE_STATUSES = {
    QueueStatus.WAITING.value,
    QueueStatus.CALLED.value,
    QueueStatus.IN_CONSULTATION.value,
}

ALLOWED_QUEUE_TRANSITIONS: dict[QueueStatus, set[QueueStatus]] = {
    QueueStatus.WAITING: {QueueStatus.CALLED, QueueStatus.IN_CONSULTATION, QueueStatus.CANCELLED},
    QueueStatus.CALLED: {QueueStatus.IN_CONSULTATION, QueueStatus.WAITING, QueueStatus.CANCELLED},
    QueueStatus.IN_CONSULTATION: {QueueStatus.COMPLETED, QueueStatus.CANCELLED},
    QueueStatus.COMPLETED: set(),
    QueueStatus.CANCELLED: set(),
}


def _serialize_estimate(est: QueueEstimate) -> QueueEstimateOut:
    return QueueEstimateOut(
        id=est.id,
        provider_id=est.provider_id,
        queue_entry_id=est.queue_entry_id,
        patient_id=est.patient_id,
        estimated_wait_minutes=est.estimated_wait_minutes,
        calculated_at=ensure_utc(est.calculated_at),
        model_version=est.model_version,
        estimate_quality=est.estimate_quality,
        explanation=est.explanation,
    )


def _serialize_entry(db: Session, entry: QueueEntry, *, anonymize_patient: bool = False) -> dict:
    patient = db.get(Patient, entry.patient_id)
    provider = db.get(Provider, entry.provider_id)
    est = db.scalar(
        select(QueueEstimate)
        .where(QueueEstimate.queue_entry_id == entry.id)
        .order_by(QueueEstimate.calculated_at.desc())
    )
    return QueueEntryOut(
        id=entry.id,
        appointment_id=entry.appointment_id,
        patient_id="redacted" if anonymize_patient else entry.patient_id,
        patient_name="Queue Guest" if anonymize_patient else (patient.display_name if patient else "Unknown"),
        provider_id=entry.provider_id,
        provider_name=provider.display_name if provider else "Unknown",
        queue_status=QueueStatus(entry.queue_status),
        priority_source=entry.priority_source,
        position_order=entry.position_order,
        checked_in_at=ensure_utc(entry.checked_in_at),
        called_at=ensure_utc(entry.called_at),
        completed_at=ensure_utc(entry.completed_at),
        updated_at=ensure_utc(entry.updated_at),
        latest_estimate=_serialize_estimate(est) if est else None,
    ).model_dump(mode="json")


def compute_and_store_provider_estimates(db: Session, provider_id: str) -> None:
    """Transparent baseline wait-time calculation per docs/10_AI_MODULES.md."""
    settings = get_settings()
    now = utc_now()
    provider = db.get(Provider, provider_id)
    entries = db.scalars(
        select(QueueEntry)
        .where(
            and_(
                QueueEntry.provider_id == provider_id,
                QueueEntry.queue_status.in_(ACTIVE_QUEUE_STATUSES),
            )
        )
        .order_by(QueueEntry.position_order.asc(), QueueEntry.checked_in_at.asc())
    ).all()

    in_consultation_count = sum(
        1 for e in entries if e.queue_status in {QueueStatus.IN_CONSULTATION.value, QueueStatus.CALLED.value}
    )

    waiting_ahead = 0
    for entry in entries:
        is_stale = (now - ensure_utc(entry.updated_at)) > timedelta(minutes=settings.queue_stale_minutes)
        if not provider or not provider.is_active or is_stale:
            wait_minutes = None
            quality = "stale" if is_stale else "unavailable"
            explanation = "Estimate unavailable due to stale queue data or inactive provider."
        elif entry.queue_status in {QueueStatus.IN_CONSULTATION.value, QueueStatus.CALLED.value}:
            wait_minutes = 0
            quality = "adequate"
            explanation = "Patient is currently called or in consultation."
        else:
            ahead_total = waiting_ahead + in_consultation_count
            wait_minutes = ahead_total * settings.queue_avg_consultation_minutes
            quality = "adequate"
            explanation = (
                f"Based on {ahead_total} patient(s) ahead and "
                f"{settings.queue_avg_consultation_minutes}-minute baseline consultation duration."
            )
            waiting_ahead += 1

        db.add(
            QueueEstimate(
                provider_id=provider_id,
                queue_entry_id=entry.id,
                patient_id=entry.patient_id,
                estimated_wait_minutes=wait_minutes,
                calculated_at=now,
                model_version="baseline-v1",
                estimate_quality=quality,
                explanation=explanation,
            )
        )
    db.flush()


def list_queue(
    db: Session,
    current_user: User,
    *,
    provider_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict], int]:
    role = UserRole(current_user.role)
    stmt = select(QueueEntry)
    anonymize = False

    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if not own_patient:
            return [], 0
        stmt = stmt.where(QueueEntry.patient_id == own_patient.id)
    elif role == UserRole.FAMILY:
        try:
            from app.modules.family_access.service import get_granted_patient_ids

            granted = get_granted_patient_ids(db, current_user.id, "view_appointments")
        except ImportError:
            granted = set()
        if not granted:
            return [], 0
        stmt = stmt.where(QueueEntry.patient_id.in_(granted))
    elif role == UserRole.DOCTOR:
        prov = db.scalar(select(Provider).where(Provider.user_id == current_user.id))
        if not prov:
            return [], 0
        stmt = stmt.where(QueueEntry.provider_id == prov.id)
    elif role in {UserRole.RESOURCE_MANAGER, UserRole.ADMIN}:
        anonymize = role == UserRole.RESOURCE_MANAGER

    if provider_id:
        stmt = stmt.where(QueueEntry.provider_id == provider_id)

    rows = db.scalars(
        stmt.order_by(QueueEntry.position_order.asc(), QueueEntry.checked_in_at.asc())
    ).all()
    total = len(rows)
    return [_serialize_entry(db, r, anonymize_patient=anonymize) for r in rows[offset : offset + limit]], total


def check_in_queue(db: Session, current_user: User, payload: QueueCheckInRequest) -> dict:
    role = UserRole(current_user.role)
    if role not in {UserRole.RECEPTION, UserRole.NURSE, UserRole.ADMIN, UserRole.PATIENT}:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot check patients into the queue.")

    appointment: Appointment | None = None
    patient_id = payload.patient_id
    provider_id = payload.provider_id

    if payload.appointment_id:
        appointment = db.get(Appointment, payload.appointment_id)
        if not appointment:
            raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Appointment not found.")
        if appointment.status in {AppointmentStatus.CANCELLED.value, AppointmentStatus.COMPLETED.value}:
            raise AppError(status.HTTP_400_BAD_REQUEST, "INVALID_APPOINTMENT", "Cannot check in a closed appointment.")
        existing_for_appt = db.scalar(
            select(QueueEntry).where(QueueEntry.appointment_id == appointment.id)
        )
        if existing_for_appt:
            raise AppError(status.HTTP_409_CONFLICT, "ALREADY_CHECKED_IN", "Appointment is already checked in.")
        patient_id = appointment.patient_id
        provider_id = appointment.provider_id
        appointment.status = AppointmentStatus.CHECKED_IN.value
    else:
        if not patient_id or not provider_id:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "VALIDATION_ERROR",
                "Provide appointment_id or both patient_id and provider_id.",
            )

    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if not own_patient or own_patient.id != patient_id:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Patients may only check themselves in.")

    patient = db.get(Patient, patient_id)
    provider = db.get(Provider, provider_id)
    if not patient or not provider:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Patient or provider not found.")

    max_pos = db.scalar(
        select(func.max(QueueEntry.position_order)).where(
            and_(
                QueueEntry.provider_id == provider.id,
                QueueEntry.queue_status.in_(ACTIVE_QUEUE_STATUSES),
            )
        )
    )
    next_pos = (max_pos or 0) + 1

    entry = QueueEntry(
        appointment_id=appointment.id if appointment else None,
        patient_id=patient.id,
        provider_id=provider.id,
        queue_status=QueueStatus.WAITING.value,
        priority_source=payload.priority_source if role != UserRole.PATIENT else "Standard",
        position_order=next_pos,
        checked_in_at=utc_now(),
    )
    db.add(entry)
    db.flush()

    compute_and_store_provider_estimates(db, provider.id)

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="queue.checked_in",
        entity_type="queue_entry",
        entity_id=entry.id,
        metadata={"patient_id": patient.id, "provider_id": provider.id},
    )
    db.commit()
    db.refresh(entry)
    return _serialize_entry(db, entry)


def update_queue_status(
    db: Session,
    current_user: User,
    entry_id: str,
    payload: QueueStatusUpdate,
) -> dict:
    role = UserRole(current_user.role)
    if role not in {UserRole.DOCTOR, UserRole.NURSE, UserRole.RECEPTION, UserRole.ADMIN}:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot update queue status.")

    entry = db.get(QueueEntry, entry_id)
    if not entry:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Queue entry not found.")

    if role == UserRole.DOCTOR:
        prov = db.scalar(select(Provider).where(Provider.user_id == current_user.id))
        if not prov or entry.provider_id != prov.id:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Doctors may only update their own queue.")

    current_status = QueueStatus(entry.queue_status)
    target_status = payload.queue_status
    if target_status != current_status and target_status not in ALLOWED_QUEUE_TRANSITIONS[current_status]:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_STATUS_TRANSITION",
            f"Cannot transition queue entry from {current_status.value} to {target_status.value}.",
        )

    now = utc_now()
    entry.queue_status = target_status.value
    if target_status == QueueStatus.CALLED and entry.called_at is None:
        entry.called_at = now
    if target_status == QueueStatus.COMPLETED:
        entry.completed_at = now
        if entry.appointment_id:
            appt = db.get(Appointment, entry.appointment_id)
            if appt and appt.status != AppointmentStatus.COMPLETED.value:
                appt.status = AppointmentStatus.COMPLETED.value

    db.flush()
    compute_and_store_provider_estimates(db, entry.provider_id)

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="queue.status_updated",
        entity_type="queue_entry",
        entity_id=entry.id,
        metadata={"status": entry.queue_status},
    )
    db.commit()
    db.refresh(entry)
    return _serialize_entry(db, entry)


def get_latest_estimate(db: Session, current_user: User, patient_or_entry_id: str) -> dict:
    entry = db.get(QueueEntry, patient_or_entry_id)
    if not entry:
        entry = db.scalar(
            select(QueueEntry)
            .where(QueueEntry.patient_id == patient_or_entry_id)
            .order_by(QueueEntry.checked_in_at.desc())
        )
    if not entry:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "No queue entry found for estimate lookup.")

    role = UserRole(current_user.role)
    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if not own_patient or own_patient.id != entry.patient_id:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Cannot view another patient's estimate.")
    elif role == UserRole.FAMILY:
        try:
            from app.modules.family_access.service import has_active_family_grant

            if not has_active_family_grant(db, current_user.id, entry.patient_id, "view_appointments"):
                raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "No active family grant for estimate.")
        except ImportError as exc:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "No active family grant for estimate.") from exc
    elif role == UserRole.DOCTOR:
        prov = db.scalar(select(Provider).where(Provider.user_id == current_user.id))
        if not prov or prov.id != entry.provider_id:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Doctor is not assigned to this queue entry.")

    est = db.scalar(
        select(QueueEstimate)
        .where(QueueEstimate.queue_entry_id == entry.id)
        .order_by(QueueEstimate.calculated_at.desc())
    )
    if not est:
        return {
            "provider_id": entry.provider_id,
            "queue_entry_id": entry.id,
            "patient_id": entry.patient_id,
            "estimated_wait_minutes": None,
            "calculated_at": utc_now().isoformat(),
            "model_version": "baseline-v1",
            "estimate_quality": "unavailable",
            "explanation": "Estimate unavailable: insufficient queue data.",
            "is_approximate": True,
            "disclaimer": "Approximate estimate only — not a guaranteed consultation time.",
        }

    # Check staleness at read time so stale data never masquerades as fresh
    settings = get_settings()
    if (utc_now() - ensure_utc(entry.updated_at)) > timedelta(minutes=settings.queue_stale_minutes):
        return {
            "id": est.id,
            "provider_id": est.provider_id,
            "queue_entry_id": est.queue_entry_id,
            "patient_id": est.patient_id,
            "estimated_wait_minutes": None,
            "calculated_at": ensure_utc(est.calculated_at).isoformat(),
            "model_version": est.model_version,
            "estimate_quality": "stale",
            "explanation": "Estimate unavailable because queue data has become stale.",
            "is_approximate": True,
            "disclaimer": "Approximate estimate only — not a guaranteed consultation time.",
        }

    return _serialize_estimate(est).model_dump(mode="json")
