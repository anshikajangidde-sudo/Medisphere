from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.responses import success_response
from app.modules.alerts.schemas import (
    AlertAssignRequest,
    AlertCreate,
    AlertEscalateRequest,
    AlertResolveRequest,
)
from app.modules.alerts.service import (
    acknowledge_alert,
    assign_alert,
    escalate_alert,
    get_alert_detail,
    list_alerts,
    resolve_alert,
    submit_alert,
)
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("")
def get_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = list_alerts(db, current_user, limit=limit, offset=offset)
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})


@router.post("", status_code=status.HTTP_201_CREATED)
def create_alert(
    payload: AlertCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(submit_alert(db, current_user, payload))


@router.get("/{alert_id}")
def get_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(get_alert_detail(db, current_user, alert_id))


@router.post("/{alert_id}/acknowledge")
def post_acknowledge(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(acknowledge_alert(db, current_user, alert_id))


@router.post("/{alert_id}/assign")
def post_assign(
    alert_id: str,
    payload: AlertAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(assign_alert(db, current_user, alert_id, payload))


@router.post("/{alert_id}/escalate")
def post_escalate(
    alert_id: str,
    payload: AlertEscalateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(escalate_alert(db, current_user, alert_id, payload))


@router.post("/{alert_id}/resolve")
def post_resolve(
    alert_id: str,
    payload: AlertResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(resolve_alert(db, current_user, alert_id, payload))
