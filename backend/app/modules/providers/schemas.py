from datetime import datetime

from pydantic import BaseModel, model_validator

from app.core.enums import AvailabilityStatus


class DepartmentOut(BaseModel):
    id: str
    name: str
    code: str
    description: str | None = None


class SpecialityOut(BaseModel):
    id: str
    name: str
    description: str | None = None


class AvailabilityWindowCreate(BaseModel):
    start_at: datetime
    end_at: datetime
    status: AvailabilityStatus = AvailabilityStatus.AVAILABLE

    @model_validator(mode="after")
    def validate_range(self):
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class AvailabilityWindowOut(BaseModel):
    id: str
    provider_id: str
    start_at: datetime
    end_at: datetime
    status: AvailabilityStatus


class ProviderOut(BaseModel):
    id: str
    user_id: str
    display_name: str
    speciality_id: str
    speciality_name: str
    department_id: str
    department_name: str
    location: str | None = None
    languages: list[str] = []
    is_active: bool
    availability: list[AvailabilityWindowOut] = []
