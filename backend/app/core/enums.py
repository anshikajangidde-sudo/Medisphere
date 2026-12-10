from enum import StrEnum


class UserRole(StrEnum):
    PATIENT = "patient"
    FAMILY = "family"
    DOCTOR = "doctor"
    NURSE = "nurse"
    RECEPTION = "reception"
    RESOURCE_MANAGER = "resource_manager"
    ADMIN = "admin"


class AppointmentStatus(StrEnum):
    REQUESTED = "Requested"
    CONFIRMED = "Confirmed"
    CHECKED_IN = "CheckedIn"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    NO_SHOW = "NoShow"


class QueueStatus(StrEnum):
    WAITING = "Waiting"
    CALLED = "Called"
    IN_CONSULTATION = "InConsultation"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class AlertSourceArea(StrEnum):
    OPD = "OPD"
    OT = "OT"
    OTHER = "Other"


class AlertStatus(StrEnum):
    NEW = "New"
    ACKNOWLEDGED = "Acknowledged"
    UNDER_REVIEW = "Under Review"
    ESCALATED = "Escalated"
    UNABLE_TO_CONTACT = "Unable to Contact"
    RESOLVED = "Resolved"


class ResourceType(StrEnum):
    ROOM = "room"
    BED = "bed"
    EQUIPMENT = "equipment"


class ResourceStatus(StrEnum):
    AVAILABLE = "Available"
    OCCUPIED = "Occupied"
    RESERVED = "Reserved"
    CLEANING = "Cleaning"
    MAINTENANCE = "Maintenance"
    OUT_OF_SERVICE = "Out of Service"


class AvailabilityStatus(StrEnum):
    AVAILABLE = "Available"
    BUSY = "Busy"
    ON_LEAVE = "OnLeave"
    UNAVAILABLE = "Unavailable"
