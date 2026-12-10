from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.responses import success_response
from app.modules.auth.dependencies import get_current_user
from app.modules.queue.schemas import QueueCheckInRequest, QueueStatusUpdate
from app.modules.queue.service import (
    check_in_queue,
    get_latest_estimate,
    list_queue,
    update_queue_status,
)
from app.modules.users.models import User

router = APIRouter(prefix="/queue", tags=["queue"])


@router.get("")
def get_queue_entries(
    provider_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = list_queue(db, current_user, provider_id=provider_id, limit=limit, offset=offset)
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})


@router.post("/check-in", status_code=status.HTTP_201_CREATED)
def check_in_patient(
    payload: QueueCheckInRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(check_in_queue(db, current_user, payload))


@router.patch("/{entry_id}/status")
def patch_queue_status(
    entry_id: str,
    payload: QueueStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(update_queue_status(db, current_user, entry_id, payload))


@router.get("/estimates/{patient_or_entry_id}")
def get_queue_estimate(
    patient_or_entry_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(get_latest_estimate(db, current_user, patient_or_entry_id))
