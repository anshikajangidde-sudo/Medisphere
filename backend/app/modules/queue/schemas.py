from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import QueueStatus


class QueueCheckInRequest(BaseModel):
    appointment_id: str | None = None
    patient_id: str | None = None
    provider_id: str | None = None
    priority_source: str = Field(default="Standard", pattern="^(Standard|StaffPriority)$")


class QueueStatusUpdate(BaseModel):
    queue_status: QueueStatus


class QueueEstimateOut(BaseModel):
    id: str
    provider_id: str
    queue_entry_id: str | None
    patient_id: str
    estimated_wait_minutes: int | None
    calculated_at: datetime
    model_version: str
    estimate_quality: str | None
    explanation: str | None
    is_approximate: bool = True
    disclaimer: str = "Approximate estimate only — not a guaranteed consultation time."


class QueueEntryOut(BaseModel):
    id: str
    appointment_id: str | None
    patient_id: str
    patient_name: str
    provider_id: str
    provider_name: str
    queue_status: QueueStatus
    priority_source: str
    position_order: int
    checked_in_at: datetime
    called_at: datetime | None = None
    completed_at: datetime | None = None
    updated_at: datetime
    latest_estimate: QueueEstimateOut | None = None
