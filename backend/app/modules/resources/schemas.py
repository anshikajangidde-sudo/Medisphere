from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import AvailabilityStatus, ResourceStatus, ResourceType


class ResourceCreate(BaseModel):
    resource_type: ResourceType
    name_or_code: str = Field(min_length=2, max_length=120)
    department_id: str
    status: ResourceStatus = ResourceStatus.AVAILABLE
    location: str = Field(min_length=2, max_length=120)


class ResourceUpdate(BaseModel):
    status: ResourceStatus
    location: str | None = Field(default=None, max_length=120)


class ResourceOut(BaseModel):
    id: str
    resource_type: ResourceType
    name_or_code: str
    department_id: str
    department_name: str
    status: ResourceStatus
    location: str
    last_updated_at: datetime


class StaffAvailabilityOut(BaseModel):
    id: str
    user_id: str
    staff_name: str
    staff_role: str
    department_id: str
    department_name: str
    start_at: datetime
    end_at: datetime
    availability_status: AvailabilityStatus
