from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.core.enums import AppointmentStatus


class AppointmentCreate(BaseModel):
    patient_id: str
    provider_id: str
    speciality_id: str
    start_at: datetime
    end_at: datetime
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_times(self):
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class AppointmentUpdate(BaseModel):
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: AppointmentStatus | None = None
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_times(self):
        if (self.start_at is None) != (self.end_at is None):
            raise ValueError("Both start_at and end_at are required when rescheduling")
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class AppointmentOut(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    provider_id: str
    provider_name: str
    speciality_id: str
    speciality_name: str
    department_name: str
    start_at: datetime
    end_at: datetime
    status: AppointmentStatus
    reason: str | None = None
    created_at: datetime
    updated_at: datetime
