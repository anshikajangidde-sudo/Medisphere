from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import ResourceType
from app.core.responses import success_response
from app.modules.auth.dependencies import get_current_user
from app.modules.resources.schemas import ResourceCreate, ResourceUpdate
from app.modules.resources.service import (
    create_resource,
    list_resources,
    list_staff_availability,
    update_resource,
)
from app.modules.users.models import User

resources_router = APIRouter(prefix="/resources", tags=["resources"])
staff_router = APIRouter(prefix="/staff", tags=["resources"])


@resources_router.get("")
def get_resources(
    resource_type: ResourceType | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = list_resources(
        db, current_user, resource_type=resource_type, limit=limit, offset=offset
    )
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})


@resources_router.post("", status_code=status.HTTP_201_CREATED)
def post_resource(
    payload: ResourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(create_resource(db, current_user, payload))


@resources_router.patch("/{resource_id}")
def patch_resource(
    resource_id: str,
    payload: ResourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(update_resource(db, current_user, resource_id, payload))


@staff_router.get("/availability")
def get_staff_availability(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(list_staff_availability(db, current_user))
