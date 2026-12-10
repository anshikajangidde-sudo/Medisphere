from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.responses import success_response
from app.modules.appointments.schemas import AppointmentCreate, AppointmentUpdate
from app.modules.appointments.service import (
    cancel_appointment,
    create_appointment,
    get_appointment_detail,
    list_appointments,
    update_appointment,
)
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("")
def get_appointments(
    patient_id: str | None = Query(default=None),
    provider_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = list_appointments(
        db,
        current_user,
        patient_id=patient_id,
        provider_id=provider_id,
        limit=limit,
        offset=offset,
    )
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})


@router.post("", status_code=status.HTTP_201_CREATED)
def create_new_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    created = create_appointment(db, current_user, payload)
    return success_response(created)


@router.get("/{appointment_id}")
def get_appointment(
    appointment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(get_appointment_detail(db, current_user, appointment_id))


@router.patch("/{appointment_id}")
def patch_appointment(
    appointment_id: str,
    payload: AppointmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(update_appointment(db, current_user, appointment_id, payload))


@router.post("/{appointment_id}/cancel")
def cancel_existing_appointment(
    appointment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(cancel_appointment(db, current_user, appointment_id))
