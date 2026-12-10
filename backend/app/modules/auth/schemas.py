from pydantic import BaseModel, EmailStr, Field

from app.core.enums import UserRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthUserProfile(BaseModel):
    id: str
    email: EmailStr
    display_name: str
    role: UserRole
    is_active: bool
    patient_id: str | None = None
    provider_id: str | None = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: AuthUserProfile
