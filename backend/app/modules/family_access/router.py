from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.responses import success_response
from app.modules.auth.dependencies import get_current_user
from app.modules.family_access.schemas import FamilyGrantCreate
from app.modules.family_access.service import (
    create_access_grant,
    list_access_grants,
    list_family_patients,
    revoke_access_grant,
)
from app.modules.users.models import User

router = APIRouter(prefix="/family", tags=["family_access"])


@router.get("/patients")
def get_family_patients(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(list_family_patients(db, current_user))


@router.get("/access-grants")
def get_access_grants(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(list_access_grants(db, current_user))


@router.post("/access-grants", status_code=status.HTTP_201_CREATED)
def post_access_grant(
    payload: FamilyGrantCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(create_access_grant(db, current_user, payload))


@router.post("/access-grants/{grant_id}/revoke")
def post_revoke_grant(
    grant_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(revoke_access_grant(db, current_user, grant_id))
