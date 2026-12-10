from typing import Any

from sqlalchemy.orm import Session

from app.core.time import utc_now
from app.modules.audit.models import AuditEvent


def record_audit_event(
    db: Session,
    *,
    actor_user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str,
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    """Persist a minimized audit trail record within the active DB transaction."""
    event = AuditEvent(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        occurred_at=utc_now(),
        metadata_json=metadata or {},
    )
    db.add(event)
    db.flush()
    return event
