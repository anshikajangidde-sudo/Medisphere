from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

FamilyPermission = Literal["view_appointments", "manage_appointments"]


class FamilyGrantCreate(BaseModel):
    patient_id: str
    family_user_id: str | None = None
    family_email: EmailStr | None = None
    family_name: str | None = Field(default=None, min_length=2, max_length=120)
    family_password: str | None = Field(default=None, min_length=8, max_length=128)
    relationship_label: str | None = Field(default=None, max_length=64)
    permissions: list[FamilyPermission] = Field(min_length=1)
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def require_family_target(self):
        if not self.family_user_id and not self.family_email:
            raise ValueError("Provide either family_user_id or family_email")
        return self


class FamilyGrantUpdate(BaseModel):
    permissions: list[FamilyPermission] | None = Field(default=None, min_length=1)
    relationship_label: str | None = Field(default=None, max_length=64)
    family_name: str | None = Field(default=None, min_length=2, max_length=120)
    expires_at: datetime | None = None
    clear_expiry: bool = False


class FamilyGrantOut(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    family_user_id: str
    family_user_name: str
    family_user_email: str
    granted_by_user_id: str | None
    relationship_label: str | None = None
    permissions: list[str]
    status: Literal["Active", "Expired", "Revoked"]
    granted_at: datetime
    expires_at: datetime | None = None
    revoked_at: datetime | None = None


class GrantedPatientOut(BaseModel):
    patient_id: str
    patient_reference: str
    display_name: str
    relationship_label: str | None = None
    permissions: list[str]
    expires_at: datetime | None = None


class FamilyMemberOptionOut(BaseModel):
    id: str
    display_name: str
    email: str
