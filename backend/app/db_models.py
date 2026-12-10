"""Central model registry for SQLAlchemy metadata and Alembic migrations."""

from app.core.database import Base
from app.modules.appointments.models import Appointment
from app.modules.audit.models import AuditEvent
from app.modules.patients.models import Patient
from app.modules.providers.models import Department, Provider, ProviderAvailability, Speciality
from app.modules.users.models import RevokedToken, User

__all__ = [
    "Base",
    "AuditEvent",
    "User",
    "RevokedToken",
    "Patient",
    "Department",
    "Speciality",
    "Provider",
    "ProviderAvailability",
    "Appointment",
]
