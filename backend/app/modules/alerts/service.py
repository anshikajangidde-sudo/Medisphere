from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.enums import AlertSourceArea, AlertStatus, UserRole
from app.core.responses import AppError
from app.core.time import ensure_utc, utc_now
from app.modules.alerts.models import EmergencyAlert
from app.modules.alerts.schemas import (
    AlertAssignRequest,
    AlertCreate,
    AlertEscalateRequest,
    AlertOut,
    AlertResolveRequest,
)
from app.modules.audit.service import record_audit_event
from app.modules.patients.models import Patient
from app.modules.users.models import User

CLINICAL_REVIEW_ROLES = {UserRole.DOCTOR, UserRole.NURSE}

ALLOWED_ALERT_TRANSITIONS: dict[AlertStatus, set[AlertStatus]] = {
    AlertStatus.NEW: {AlertStatus.ACKNOWLEDGED, AlertStatus.ESCALATED},
    AlertStatus.ACKNOWLEDGED: {
        AlertStatus.UNDER_REVIEW,
        AlertStatus.ESCALATED,
        AlertStatus.UNABLE_TO_CONTACT,
        AlertStatus.RESOLVED,
    },
    AlertStatus.UNDER_REVIEW: {
        AlertStatus.ESCALATED,
        AlertStatus.UNABLE_TO_CONTACT,
        AlertStatus.RESOLVED,
    },
    AlertStatus.ESCALATED: {
        AlertStatus.UNDER_REVIEW,
        AlertStatus.UNABLE_TO_CONTACT,
        AlertStatus.RESOLVED,
    },
    AlertStatus.UNABLE_TO_CONTACT: {
        AlertStatus.UNDER_REVIEW,
        AlertStatus.ESCALATED,
        AlertStatus.RESOLVED,
    },
    AlertStatus.RESOLVED: set(),
}


def _queue_for_source(source: AlertSourceArea) -> str:
    if source == AlertSourceArea.OPD:
        return "OPD Clinical Review Queue"
    if source == AlertSourceArea.OT:
        return "OT Clinical Review Queue"
    return "General Clinical Review Queue"


def _serialize_alert(db: Session, alert: EmergencyAlert, *, include_clinical_notes: bool) -> dict:
    patient = db.get(Patient, alert.patient_id) if alert.patient_id else None
    submitter = db.get(User, alert.submitted_by)
    assignee = db.get(User, alert.assigned_to) if alert.assigned_to else None
    current_status = AlertStatus(alert.status)
    return AlertOut(
        id=alert.id,
        patient_id=alert.patient_id if include_clinical_notes or alert.patient_id else None,
        patient_name=patient.display_name if patient else None,
        source_area=AlertSourceArea(alert.source_area),
        summary=alert.summary if include_clinical_notes else alert.summary[:160],
        submitted_by=alert.submitted_by,
        submitter_name=submitter.display_name if submitter else "Unknown",
        assigned_to=alert.assigned_to,
        assigned_to_name=assignee.display_name if assignee else None,
        review_queue=alert.review_queue,
        status=current_status,
        priority_label=alert.priority_label,
        is_clinically_assessed=current_status
        in {AlertStatus.UNDER_REVIEW, AlertStatus.RESOLVED, AlertStatus.UNABLE_TO_CONTACT},
        created_at=ensure_utc(alert.created_at),
        acknowledged_at=ensure_utc(alert.acknowledged_at),
        resolved_at=ensure_utc(alert.resolved_at),
        resolution_note=alert.resolution_note if include_clinical_notes else None,
    ).model_dump(mode="json")


def list_alerts(db: Session, current_user: User, limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
    role = UserRole(current_user.role)
    if role == UserRole.RESOURCE_MANAGER:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Resource managers cannot view clinical alerts.")

    stmt = select(EmergencyAlert)
    include_clinical_notes = role in CLINICAL_REVIEW_ROLES

    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if own_patient:
            stmt = stmt.where(
                or_(
                    EmergencyAlert.submitted_by == current_user.id,
                    EmergencyAlert.patient_id == own_patient.id,
                )
            )
        else:
            stmt = stmt.where(EmergencyAlert.submitted_by == current_user.id)
    elif role == UserRole.FAMILY:
        try:
            from app.modules.family_access.service import get_granted_patient_ids

            granted = get_granted_patient_ids(db, current_user.id, "view_appointments")
        except ImportError:
            granted = set()
        if granted:
            stmt = stmt.where(
                or_(
                    EmergencyAlert.submitted_by == current_user.id,
                    EmergencyAlert.patient_id.in_(granted),
                )
            )
        else:
            stmt = stmt.where(EmergencyAlert.submitted_by == current_user.id)

    rows = db.scalars(stmt.order_by(EmergencyAlert.created_at.desc())).all()
    total = len(rows)
    return [
        _serialize_alert(db, row, include_clinical_notes=include_clinical_notes)
        for row in rows[offset : offset + limit]
    ], total


def _get_accessible_alert(db: Session, current_user: User, alert_id: str) -> EmergencyAlert:
    role = UserRole(current_user.role)
    if role == UserRole.RESOURCE_MANAGER:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Resource managers cannot access alerts.")

    alert = db.get(EmergencyAlert, alert_id)
    if not alert:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Alert not found.")

    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if alert.submitted_by != current_user.id and (not own_patient or alert.patient_id != own_patient.id):
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Cannot view another patient's alert.")
    elif role == UserRole.FAMILY:
        if alert.submitted_by != current_user.id:
            granted = set()
            try:
                from app.modules.family_access.service import get_granted_patient_ids

                granted = get_granted_patient_ids(db, current_user.id, "view_appointments")
            except ImportError:
                pass
            if not alert.patient_id or alert.patient_id not in granted:
                raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Cannot access this alert.")

    return alert


def get_alert_detail(db: Session, current_user: User, alert_id: str) -> dict:
    alert = _get_accessible_alert(db, current_user, alert_id)
    include_notes = UserRole(current_user.role) in CLINICAL_REVIEW_ROLES
    return _serialize_alert(db, alert, include_clinical_notes=include_notes)


def submit_alert(db: Session, current_user: User, payload: AlertCreate) -> dict:
    role = UserRole(current_user.role)
    if role == UserRole.RESOURCE_MANAGER:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Resource managers cannot submit clinical alerts.")

    patient_id = payload.patient_id
    if role == UserRole.PATIENT:
        own_patient = db.scalar(select(Patient).where(Patient.user_id == current_user.id))
        if patient_id and (not own_patient or patient_id != own_patient.id):
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Patients may only submit alerts for themselves.")
        patient_id = own_patient.id if own_patient else None
    elif role == UserRole.FAMILY and patient_id:
        try:
            from app.modules.family_access.service import has_active_family_grant

            if not has_active_family_grant(db, current_user.id, patient_id, "view_appointments"):
                raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "No active family grant for patient.")
        except ImportError as exc:
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "No active family grant for patient.") from exc

    if patient_id and not db.get(Patient, patient_id):
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Referenced patient not found.")

    alert = EmergencyAlert(
        patient_id=patient_id,
        source_area=payload.source_area.value,
        summary=payload.summary.strip(),
        submitted_by=current_user.id,
        review_queue=_queue_for_source(payload.source_area),
        status=AlertStatus.NEW.value,
        priority_label=payload.priority_label.strip() if payload.priority_label else None,
        created_at=utc_now(),
    )
    db.add(alert)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="alert.submitted",
        entity_type="emergency_alert",
        entity_id=alert.id,
        metadata={"source_area": alert.source_area, "review_queue": alert.review_queue},
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(db, alert, include_clinical_notes=role in CLINICAL_REVIEW_ROLES)


def _assert_transition(alert: EmergencyAlert, target: AlertStatus) -> None:
    current = AlertStatus(alert.status)
    if target not in ALLOWED_ALERT_TRANSITIONS[current]:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_STATUS_TRANSITION",
            f"Cannot transition alert from {current.value} to {target.value}.",
        )


def acknowledge_alert(db: Session, current_user: User, alert_id: str) -> dict:
    if UserRole(current_user.role) not in CLINICAL_REVIEW_ROLES:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Only clinical reviewers (doctor/nurse) can acknowledge emergency alerts.",
        )
    alert = db.get(EmergencyAlert, alert_id)
    if not alert:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Alert not found.")

    _assert_transition(alert, AlertStatus.ACKNOWLEDGED)
    alert.status = AlertStatus.ACKNOWLEDGED.value
    alert.acknowledged_at = utc_now()
    if alert.assigned_to is None:
        alert.assigned_to = current_user.id

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="alert.acknowledged",
        entity_type="emergency_alert",
        entity_id=alert.id,
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(db, alert, include_clinical_notes=True)


def assign_alert(db: Session, current_user: User, alert_id: str, payload: AlertAssignRequest) -> dict:
    if UserRole(current_user.role) not in (CLINICAL_REVIEW_ROLES | {UserRole.ADMIN}):
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot assign clinical alerts.")

    alert = db.get(EmergencyAlert, alert_id)
    if not alert:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Alert not found.")

    assignee = db.get(User, payload.assigned_to_user_id)
    if not assignee or UserRole(assignee.role) not in CLINICAL_REVIEW_ROLES:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_ASSIGNEE",
            "Alerts must be assigned to an active doctor or nurse reviewer.",
        )

    alert.assigned_to = assignee.id
    if alert.status == AlertStatus.ACKNOWLEDGED.value:
        alert.status = AlertStatus.UNDER_REVIEW.value

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="alert.assigned",
        entity_type="emergency_alert",
        entity_id=alert.id,
        metadata={"assigned_to": assignee.id},
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(db, alert, include_clinical_notes=UserRole(current_user.role) in CLINICAL_REVIEW_ROLES)


def escalate_alert(db: Session, current_user: User, alert_id: str, payload: AlertEscalateRequest) -> dict:
    if UserRole(current_user.role) not in (CLINICAL_REVIEW_ROLES | {UserRole.RECEPTION, UserRole.ADMIN}):
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot escalate alerts.")

    alert = db.get(EmergencyAlert, alert_id)
    if not alert:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Alert not found.")

    _assert_transition(alert, AlertStatus.ESCALATED)
    alert.status = AlertStatus.ESCALATED.value
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="alert.escalated",
        entity_type="emergency_alert",
        entity_id=alert.id,
        metadata={"reason": payload.reason.strip()},
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(db, alert, include_clinical_notes=UserRole(current_user.role) in CLINICAL_REVIEW_ROLES)


def resolve_alert(db: Session, current_user: User, alert_id: str, payload: AlertResolveRequest) -> dict:
    if UserRole(current_user.role) not in CLINICAL_REVIEW_ROLES:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Only authorised clinical reviewers (doctor/nurse) can record alert disposition.",
        )

    if payload.disposition_status not in {AlertStatus.RESOLVED, AlertStatus.UNABLE_TO_CONTACT}:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_DISPOSITION",
            "Disposition status must be Resolved or Unable to Contact.",
        )

    alert = db.get(EmergencyAlert, alert_id)
    if not alert:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Alert not found.")

    _assert_transition(alert, payload.disposition_status)
    alert.status = payload.disposition_status.value
    alert.resolution_note = payload.resolution_note.strip()
    alert.resolved_at = utc_now()

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="alert.resolved",
        entity_type="emergency_alert",
        entity_id=alert.id,
        metadata={"disposition": alert.status},
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(db, alert, include_clinical_notes=True)
