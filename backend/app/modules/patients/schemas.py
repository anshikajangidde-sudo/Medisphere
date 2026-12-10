from datetime import date, datetime

from pydantic import BaseModel, Field


class PatientCreate(BaseModel):
    patient_reference: str = Field(min_length=3, max_length=32)
    display_name: str = Field(min_length=2, max_length=120)
    date_of_birth: date | None = None
    contact_details: str | None = Field(default=None, max_length=200)
    user_id: str | None = None


class PatientOut(BaseModel):
    id: str
    user_id: str | None
    patient_reference: str
    display_name: str
    date_of_birth: date | None = None
    contact_details: str | None = None
    created_at: datetime
    updated_at: datetime
