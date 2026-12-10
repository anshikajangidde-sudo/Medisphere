from enum import Enum


class UserRole(str, Enum):
    PATIENT = "patient"
    FAMILY = "family"
    DOCTOR = "doctor"
    NURSE = "nurse"
    RECEPTION = "reception"
    RESOURCE_MANAGER = "resource_manager"
    ADMIN = "admin"


class AppointmentStatus(str, Enum):
    REQUESTED = "Requested"
    CONFIRMED = "Confirmed"
    CHECKED_IN = "CheckedIn"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    NO_SHOW = "NoShow"


class QueueStatus(str, Enum):
    WAITING = "Waiting"
    CALLED = "Called"
    IN_CONSULTATION = "InConsultation"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class AlertSourceArea(str, Enum):
    OPD = "OPD"
    OT = "OT"
    OTHER = "Other"


class AlertStatus(str, Enum):
    NEW = "New"
    ACKNOWLEDGED = "Acknowledged"
    UNDER_REVIEW = "Under Review"
    ESCALATED = "Escalated"
    UNABLE_TO_CONTACT = "Unable to Contact"
    RESOLVED = "Resolved"


class ResourceType(str, Enum):
    ROOM = "room"
    BED = "bed"
    EQUIPMENT = "equipment"


class ResourceStatus(str, Enum):
    AVAILABLE = "Available"
    OCCUPIED = "Occupied"
    RESERVED = "Reserved"
    CLEANING = "Cleaning"
    MAINTENANCE = "Maintenance"
    OUT_OF_SERVICE = "Out of Service"


class AvailabilityStatus(str, Enum):
    AVAILABLE = "Available"
    BUSY = "Busy"
    ON_LEAVE = "OnLeave"
    UNAVAILABLE = "Unavailable"
