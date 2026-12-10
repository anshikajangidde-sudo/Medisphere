from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import AlertSourceArea, AlertStatus


class AlertCreate(BaseModel):
    patient_id: str | None = None
    source_area: AlertSourceArea
    summary: str = Field(min_length=5, max_length=500)
    priority_label: str | None = Field(default=None, max_length=32)


class AlertAssignRequest(BaseModel):
    assigned_to_user_id: str


class AlertResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=3, max_length=500)
    disposition_status: AlertStatus = AlertStatus.RESOLVED


class AlertEscalateRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class AlertOut(BaseModel):
    id: str
    patient_id: str | None
    patient_name: str | None
    source_area: AlertSourceArea
    summary: str
    submitted_by: str
    submitter_name: str
    assigned_to: str | None
    assigned_to_name: str | None
    review_queue: str
    status: AlertStatus
    priority_label: str | None
    is_clinically_assessed: bool
    created_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None
    resolution_note: str | None = None
    safety_notice: str = (
        "Not an emergency service. Follow established hospital emergency procedures "
        "or contact local emergency services."
    )
