from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.responses import success_response
from app.modules.auth.dependencies import get_current_user
from app.modules.providers.schemas import AvailabilityWindowCreate
from app.modules.providers.service import (
    add_provider_availability,
    get_provider_detail,
    list_departments,
    list_specialities,
    search_providers,
)
from app.modules.users.models import User

specialities_router = APIRouter(prefix="/specialities", tags=["providers"])
departments_router = APIRouter(prefix="/departments", tags=["providers"])
providers_router = APIRouter(prefix="/providers", tags=["providers"])


@specialities_router.get("")
def get_specialities(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return success_response(list_specialities(db))


@departments_router.get("")
def get_departments(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return success_response(list_departments(db))


@providers_router.get("")
def get_providers(
    speciality_id: str | None = Query(default=None),
    active_only: bool = Query(default=True),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    items, total = search_providers(
        db,
        speciality_id=speciality_id,
        active_only=active_only,
        query=q,
        limit=limit,
        offset=offset,
    )
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})


@providers_router.get("/{provider_id}")
def get_provider(
    provider_id: str,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return success_response(get_provider_detail(db, provider_id))


@providers_router.post("/{provider_id}/availability", status_code=status.HTTP_201_CREATED)
def create_availability_window(
    provider_id: str,
    payload: AvailabilityWindowCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    created = add_provider_availability(db, current_user, provider_id, payload)
    return success_response(created)
