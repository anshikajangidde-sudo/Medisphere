from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import UserRole
from app.core.responses import success_response
from app.modules.auth.dependencies import get_current_user
from app.modules.patients.schemas import PatientCreate
from app.modules.patients.service import (
    assert_can_view_patient,
    create_patient_record,
    list_permitted_patients,
    serialize_patient,
)
from app.modules.users.models import User

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("")
def list_patients(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = list_permitted_patients(db, current_user, limit=limit, offset=offset)
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})


@router.post("", status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: PatientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    created = create_patient_record(db, current_user, payload)
    return success_response(created)


@router.get("/{patient_id}")
def get_patient(
    patient_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    patient = assert_can_view_patient(db, current_user, patient_id)
    limited = UserRole(current_user.role) == UserRole.ADMIN
    return success_response(serialize_patient(patient, limited=limited))
