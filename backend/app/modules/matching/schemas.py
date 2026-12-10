from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class TimeRange(BaseModel):
    start: datetime
    end: datetime

    @model_validator(mode="after")
    def validate_range(self):
        if self.end <= self.start:
            raise ValueError("preferred_time_range.end must be after start")
        return self


class MatchPreferences(BaseModel):
    preferred_language: str | None = None
    preferred_location: str | None = None


class DoctorMatchRequest(BaseModel):
    speciality_id: str
    preferred_time_range: TimeRange
    preferences: MatchPreferences = Field(default_factory=MatchPreferences)
    slot_duration_minutes: int = Field(default=30, ge=15, le=120)


class CandidateSlot(BaseModel):
    start_at: datetime
    end_at: datetime


class DoctorMatchItem(BaseModel):
    provider_id: str
    display_name: str
    speciality_id: str
    speciality_name: str
    department_name: str
    location: str | None
    languages: list[str]
    score: int
    reasons: list[str]
    available_slots: list[CandidateSlot]
