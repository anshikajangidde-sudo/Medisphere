from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import UserRole
from app.core.responses import success_response
from app.core.time import ensure_utc
from app.modules.audit.models import AuditEvent
from app.modules.auth.dependencies import require_roles
from app.modules.users.models import User

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditEventOut(BaseModel):
    id: str
    actor_user_id: str | None
    action: str
    entity_type: str
    entity_id: str
    occurred_at: datetime
    metadata: dict


@router.get("")
def list_audit_events(
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    stmt = select(AuditEvent)
    count_stmt = select(func.count(AuditEvent.id))
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
        count_stmt = count_stmt.where(AuditEvent.entity_type == entity_type)

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        stmt.order_by(AuditEvent.occurred_at.desc()).offset(offset).limit(limit)
    ).all()

    items = [
        AuditEventOut(
            id=row.id,
            actor_user_id=row.actor_user_id,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            occurred_at=ensure_utc(row.occurred_at),
            metadata=row.metadata_json or {},
        ).model_dump(mode="json")
        for row in rows
    ]
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})
