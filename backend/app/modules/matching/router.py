from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.responses import success_response
from app.modules.auth.dependencies import get_current_user
from app.modules.matching.schemas import DoctorMatchRequest
from app.modules.matching.service import find_matching_doctors
from app.modules.users.models import User

router = APIRouter(prefix="/doctor-matches", tags=["matching"])


@router.post("")
def match_doctors(
    payload: DoctorMatchRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    result = find_matching_doctors(db, payload)
    return success_response(result)
