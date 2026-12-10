from datetime import datetime, timedelta

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.enums import AvailabilityStatus
from app.core.time import ensure_utc
from app.modules.appointments.models import Appointment
from app.modules.appointments.service import ACTIVE_BOOKING_STATUSES
from app.modules.matching.schemas import CandidateSlot, DoctorMatchItem, DoctorMatchRequest
from app.modules.providers.models import Department, Provider, ProviderAvailability, Speciality


def _compute_open_slots(
    windows: list[ProviderAvailability],
    existing_appointments: list[Appointment],
    req_start: datetime,
    req_end: datetime,
    slot_minutes: int,
    max_slots: int = 8,
) -> list[CandidateSlot]:
    step = timedelta(minutes=slot_minutes)
    slots: list[CandidateSlot] = []

    for win in windows:
        w_start = max(ensure_utc(win.start_at), req_start)
        w_end = min(ensure_utc(win.end_at), req_end)
        cursor = w_start
        while cursor + step <= w_end:
            slot_end = cursor + step
            overlaps = any(
                ensure_utc(appt.start_at) < slot_end and ensure_utc(appt.end_at) > cursor
                for appt in existing_appointments
            )
            if not overlaps:
                slots.append(CandidateSlot(start_at=cursor, end_at=slot_end))
                if len(slots) >= max_slots:
                    return slots
            cursor += step
    return slots


def find_matching_doctors(db: Session, payload: DoctorMatchRequest) -> dict:
    """Deterministic doctor matching per docs/10_AI_MODULES.md."""
    req_start = ensure_utc(payload.preferred_time_range.start)
    req_end = ensure_utc(payload.preferred_time_range.end)

    speciality = db.get(Speciality, payload.speciality_id)
    if not speciality:
        return {
            "matches": [],
            "safety_notice": "Administrative recommendation only — does not determine diagnosis or clinical urgency.",
        }

    providers = db.scalars(
        select(Provider).where(
            and_(
                Provider.speciality_id == payload.speciality_id,
                Provider.is_active.is_(True),
            )
        )
    ).all()

    results: list[DoctorMatchItem] = []
    pref_lang = (
        payload.preferences.preferred_language.strip().lower() if payload.preferences.preferred_language else None
    )
    pref_loc = (
        payload.preferences.preferred_location.strip().lower() if payload.preferences.preferred_location else None
    )

    for provider in providers:
        windows = db.scalars(
            select(ProviderAvailability)
            .where(
                and_(
                    ProviderAvailability.provider_id == provider.id,
                    ProviderAvailability.status == AvailabilityStatus.AVAILABLE.value,
                    ProviderAvailability.end_at > req_start,
                    ProviderAvailability.start_at < req_end,
                )
            )
            .order_by(ProviderAvailability.start_at.asc())
        ).all()
        if not windows:
            continue

        existing_appts = db.scalars(
            select(Appointment).where(
                and_(
                    Appointment.provider_id == provider.id,
                    Appointment.status.in_(ACTIVE_BOOKING_STATUSES),
                    Appointment.end_at > req_start,
                    Appointment.start_at < req_end,
                )
            )
        ).all()

        slots = _compute_open_slots(
            windows,
            existing_appts,
            req_start,
            req_end,
            payload.slot_duration_minutes,
        )
        if not slots:
            continue

        department = db.get(Department, provider.department_id)
        reasons = [
            f"Matches requested speciality ({speciality.name})",
            "Available in the selected time range",
        ]
        score = 50

        languages = provider.languages or []
        if pref_lang and any(lang.lower() == pref_lang for lang in languages):
            score += 20
            reasons.append(f"Matches preferred language ({payload.preferences.preferred_language})")

        if pref_loc and provider.location and pref_loc in provider.location.lower():
            score += 15
            reasons.append(f"Matches preferred location ({provider.location})")

        results.append(
            DoctorMatchItem(
                provider_id=provider.id,
                display_name=provider.display_name,
                speciality_id=speciality.id,
                speciality_name=speciality.name,
                department_name=department.name if department else "Unknown",
                location=provider.location,
                languages=languages,
                score=score,
                reasons=reasons,
                available_slots=slots,
            )
        )

    results.sort(key=lambda item: (-item.score, item.available_slots[0].start_at, item.display_name))
    return {
        "matches": [item.model_dump(mode="json") for item in results],
        "safety_notice": "Administrative recommendation only — does not determine diagnosis or clinical urgency.",
    }
