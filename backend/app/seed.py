"""Synthetic demo data seeder for Medisphere (never use real patient data)."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.enums import (
    AlertSourceArea,
    AlertStatus,
    AppointmentStatus,
    AvailabilityStatus,
    ResourceStatus,
    ResourceType,
    UserRole,
)
from app.core.security import hash_password
from app.modules.alerts.models import EmergencyAlert
from app.modules.appointments.models import Appointment
from app.modules.family_access.models import FamilyAccessGrant
from app.modules.inventory.models import MedicineBatch, MedicineItem
from app.modules.patients.models import Patient
from app.modules.providers.models import Department, Provider, ProviderAvailability, Speciality
from app.modules.resources.models import Resource, StaffAvailability
from app.modules.users.models import User

DEMO_PASSWORD = "DemoPass!2026"
_SEED_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "medisphere.demo.seed.v1")


def _det_id(key: str) -> str:
    """Return a deterministic UUID string so ephemeral serverless instances share identical seed IDs."""
    return str(uuid.uuid5(_SEED_NAMESPACE, key))


def _get_or_create_user(db: Session, email: str, display_name: str, role: UserRole) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user:
        return user
    user = User(
        id=_det_id(f"user:{email}"),
        email=email,
        password_hash=hash_password(DEMO_PASSWORD),
        display_name=display_name,
        role=role.value,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _get_or_create_department(db: Session, code: str, name: str, description: str) -> Department:
    dept = db.scalar(select(Department).where(Department.code == code))
    if dept:
        return dept
    dept = Department(id=_det_id(f"department:{code}"), code=code, name=name, description=description)
    db.add(dept)
    db.flush()
    return dept


def _get_or_create_speciality(db: Session, name: str, description: str) -> Speciality:
    spec = db.scalar(select(Speciality).where(Speciality.name == name))
    if spec:
        return spec
    spec = Speciality(id=_det_id(f"speciality:{name}"), name=name, description=description)
    db.add(spec)
    db.flush()
    return spec


def seed_demo_data(db: Session) -> dict[str, str]:
    """Idempotently populate synthetic demo records for all phases with deterministic IDs."""
    # Users across all 7 roles
    admin = _get_or_create_user(db, "admin@medisphere.demo", "Demo Admin", UserRole.ADMIN)
    reception = _get_or_create_user(db, "reception@medisphere.demo", "Demo Reception Desk", UserRole.RECEPTION)
    nurse = _get_or_create_user(db, "nurse@medisphere.demo", "Nurse Asha (Demo)", UserRole.NURSE)
    resource_mgr = _get_or_create_user(
        db, "resources@medisphere.demo", "Resource Manager (Demo)", UserRole.RESOURCE_MANAGER
    )
    doc_user_1 = _get_or_create_user(db, "dr.mehta@medisphere.demo", "Dr. Rohan Mehta (Demo)", UserRole.DOCTOR)
    doc_user_2 = _get_or_create_user(db, "dr.iyer@medisphere.demo", "Dr. Kavya Iyer (Demo)", UserRole.DOCTOR)
    doc_user_3 = _get_or_create_user(db, "dr.khan@medisphere.demo", "Dr. Tariq Khan (Demo)", UserRole.DOCTOR)
    doc_user_4 = _get_or_create_user(db, "dr.verma@medisphere.demo", "Dr. Sneha Verma (Demo)", UserRole.DOCTOR)
    patient_user_1 = _get_or_create_user(db, "patient.ananya@medisphere.demo", "Ananya Rao (Demo)", UserRole.PATIENT)
    patient_user_2 = _get_or_create_user(db, "patient.vikram@medisphere.demo", "Vikram Sen (Demo)", UserRole.PATIENT)
    family_user = _get_or_create_user(db, "family.priya@medisphere.demo", "Priya Rao (Demo)", UserRole.FAMILY)

    # Departments
    dept_opd = _get_or_create_department(db, "OPD", "Outpatient Department", "General & specialist outpatient care")
    dept_ot = _get_or_create_department(db, "OT", "Operation Theatre", "Surgical suites and perioperative care")
    dept_cardio = _get_or_create_department(db, "CARD", "Cardiology Wing", "Cardiology consultations and diagnostics")

    # Specialities
    spec_gen = _get_or_create_speciality(db, "General Medicine", "Primary outpatient adult consultations")
    spec_cardio = _get_or_create_speciality(db, "Cardiology", "Heart and vascular outpatient consultations")
    spec_ortho = _get_or_create_speciality(db, "Orthopedics", "Musculoskeletal and joint consultations")

    # Providers
    def ensure_provider(
        user: User,
        speciality: Speciality,
        department: Department,
        location: str,
        languages: list[str],
    ) -> Provider:
        prov = db.scalar(select(Provider).where(Provider.user_id == user.id))
        if prov:
            return prov
        prov = Provider(
            id=_det_id(f"provider:{user.email}"),
            user_id=user.id,
            display_name=user.display_name,
            speciality_id=speciality.id,
            department_id=department.id,
            location=location,
            languages=languages,
            is_active=True,
        )
        db.add(prov)
        db.flush()
        return prov

    prov_1 = ensure_provider(doc_user_1, spec_gen, dept_opd, "OPD Wing A", ["English", "Hindi"])
    prov_2 = ensure_provider(doc_user_2, spec_cardio, dept_cardio, "Cardiology Wing B", ["English", "Tamil"])
    prov_3 = ensure_provider(doc_user_3, spec_ortho, dept_ot, "Surgical OPD C", ["English", "Hindi", "Urdu"])
    prov_4 = ensure_provider(doc_user_4, spec_gen, dept_opd, "OPD Wing B", ["English", "Kannada"])

    # Availability windows for today and next 2 days
    base_day = datetime.now(UTC).replace(hour=9, minute=0, second=0, microsecond=0)
    for prov in (prov_1, prov_2, prov_3, prov_4):
        existing_windows = db.scalars(
            select(ProviderAvailability).where(ProviderAvailability.provider_id == prov.id)
        ).all()
        if not existing_windows:
            for day_offset in range(0, 3):
                start = base_day + timedelta(days=day_offset)
                end = start + timedelta(hours=8)
                db.add(
                    ProviderAvailability(
                        id=_det_id(f"availability:{prov.id}:{day_offset}"),
                        provider_id=prov.id,
                        start_at=start,
                        end_at=end,
                        status=AvailabilityStatus.AVAILABLE.value,
                        created_by=admin.id,
                    )
                )

    # Synthetic Patients
    def ensure_patient(ref: str, name: str, dob: date, contact: str, user: User | None) -> Patient:
        pat = db.scalar(select(Patient).where(Patient.patient_reference == ref))
        if pat:
            return pat
        pat = Patient(
            id=_det_id(f"patient:{ref}"),
            patient_reference=ref,
            display_name=name,
            date_of_birth=dob,
            contact_details=contact,
            user_id=user.id if user else None,
        )
        db.add(pat)
        db.flush()
        return pat

    pat_1 = ensure_patient("SYNTH-PAT-001", "Ananya Rao (Demo)", date(1992, 5, 14), "+91-000-000-0101", patient_user_1)
    pat_2 = ensure_patient("SYNTH-PAT-002", "Vikram Sen (Demo)", date(1985, 11, 3), "+91-000-000-0102", patient_user_2)
    pat_3 = ensure_patient("SYNTH-PAT-003", "Meera Nair (Demo)", date(1960, 2, 20), "+91-000-000-0103", None)

    # Synthetic Appointments
    existing_appts = db.scalars(select(Appointment)).all()
    if not existing_appts:
        appt_1 = Appointment(
            id=_det_id("appointment:1"),
            patient_id=pat_1.id,
            provider_id=prov_1.id,
            speciality_id=spec_gen.id,
            start_at=base_day + timedelta(hours=1),
            end_at=base_day + timedelta(hours=1, minutes=30),
            status=AppointmentStatus.CONFIRMED.value,
            reason="Routine outpatient follow-up (synthetic)",
            created_by=reception.id,
        )
        appt_2 = Appointment(
            id=_det_id("appointment:2"),
            patient_id=pat_2.id,
            provider_id=prov_2.id,
            speciality_id=spec_cardio.id,
            start_at=base_day + timedelta(days=1, hours=2),
            end_at=base_day + timedelta(days=1, hours=2, minutes=30),
            status=AppointmentStatus.CONFIRMED.value,
            reason="Cardiology consultation (synthetic)",
            created_by=reception.id,
        )
        db.add_all([appt_1, appt_2])
        db.flush()
    else:
        appt_1 = existing_appts[0]

    # Synthetic Resources (rooms & beds)
    if not db.scalars(select(Resource)).all():
        res_1 = Resource(
            id=_det_id("resource:OPD-RM-101"),
            resource_type=ResourceType.ROOM.value,
            name_or_code="OPD-RM-101",
            department_id=dept_opd.id,
            status=ResourceStatus.AVAILABLE.value,
            location="OPD Wing A",
        )
        res_2 = Resource(
            id=_det_id("resource:CARD-BED-04"),
            resource_type=ResourceType.BED.value,
            name_or_code="CARD-BED-04",
            department_id=dept_cardio.id,
            status=ResourceStatus.OCCUPIED.value,
            location="Cardiology Ward 2",
        )
        res_3 = Resource(
            id=_det_id("resource:OT-SUITE-01"),
            resource_type=ResourceType.ROOM.value,
            name_or_code="OT-SUITE-01",
            department_id=dept_ot.id,
            status=ResourceStatus.CLEANING.value,
            location="Surgical Floor 3",
        )
        db.add_all([res_1, res_2, res_3])
        db.flush()
    else:
        res_1 = db.scalars(select(Resource)).first()

    # Synthetic Staff Availability
    if not db.scalars(select(StaffAvailability)).all():
        db.add_all(
            [
                StaffAvailability(
                    id=_det_id("staff_availability:1"),
                    user_id=nurse.id,
                    department_id=dept_opd.id,
                    start_at=base_day,
                    end_at=base_day + timedelta(hours=8),
                    availability_status=AvailabilityStatus.AVAILABLE.value,
                ),
                StaffAvailability(
                    id=_det_id("staff_availability:2"),
                    user_id=doc_user_1.id,
                    department_id=dept_opd.id,
                    start_at=base_day,
                    end_at=base_day + timedelta(hours=8),
                    availability_status=AvailabilityStatus.AVAILABLE.value,
                ),
            ]
        )

    # Synthetic Medicine Inventory
    today = datetime.now(UTC).date()
    if not db.scalars(select(MedicineItem)).all():
        med_1 = MedicineItem(
            id=_det_id("medicine_item:paracetamol"),
            item_name="Paracetamol (Demo Stock)",
            strength_or_form="500 mg Tablet",
            unit="tablets",
            reorder_threshold=50,
        )
        med_2 = MedicineItem(
            id=_det_id("medicine_item:amoxicillin"),
            item_name="Amoxicillin (Demo Stock)",
            strength_or_form="250 mg Capsule",
            unit="capsules",
            reorder_threshold=40,
        )
        db.add_all([med_1, med_2])
        db.flush()
        batch_1 = MedicineBatch(
            id=_det_id("medicine_batch:SYNTH-BATCH-001"),
            medicine_item_id=med_1.id,
            batch_reference="SYNTH-BATCH-001",
            quantity=120,
            expiry_date=today + timedelta(days=180),
            storage_location="Central Pharmacy Shelf A1",
        )
        batch_2 = MedicineBatch(
            id=_det_id("medicine_batch:SYNTH-BATCH-002"),
            medicine_item_id=med_2.id,
            batch_reference="SYNTH-BATCH-002",
            quantity=25,  # intentionally below reorder_threshold=40 & expiring soon
            expiry_date=today + timedelta(days=15),
            storage_location="Central Pharmacy Shelf B2",
        )
        db.add_all([batch_1, batch_2])
        db.flush()
    else:
        med_1 = db.scalars(select(MedicineItem)).first()
        batch_1 = db.scalars(select(MedicineBatch)).first()

    # Synthetic Emergency Alert (OPD review request)
    if not db.scalars(select(EmergencyAlert)).all():
        alert_1 = EmergencyAlert(
            id=_det_id("alert:1"),
            patient_id=pat_1.id,
            source_area=AlertSourceArea.OPD.value,
            summary="Synthetic demo request: patient reports sudden dizziness at OPD reception.",
            submitted_by=reception.id,
            review_queue="OPD Clinical Review Queue",
            status=AlertStatus.NEW.value,
            priority_label="Urgent Review",
        )
        db.add(alert_1)
        db.flush()
    else:
        alert_1 = db.scalars(select(EmergencyAlert)).first()

    # Synthetic Family Access Grant (Priya Rao -> Ananya Rao only; Vikram Sen is NOT granted)
    if not db.scalars(select(FamilyAccessGrant)).all():
        grant_1 = FamilyAccessGrant(
            id=_det_id("family_grant:1"),
            patient_id=pat_1.id,
            family_user_id=family_user.id,
            granted_by_user_id=patient_user_1.id,
            relationship_label="Sister (Demo)",
            permissions=["view_appointments", "manage_appointments"],
            granted_at=datetime.now(UTC),
        )
        db.add(grant_1)
        db.flush()
    else:
        grant_1 = db.scalars(select(FamilyAccessGrant)).first()

    db.commit()
    return {
        "admin_id": admin.id,
        "reception_id": reception.id,
        "nurse_id": nurse.id,
        "resource_manager_id": resource_mgr.id,
        "family_user_id": family_user.id,
        "provider_1_id": prov_1.id,
        "provider_2_id": prov_2.id,
        "provider_3_id": prov_3.id,
        "provider_4_id": prov_4.id,
        "spec_general_id": spec_gen.id,
        "spec_cardio_id": spec_cardio.id,
        "dept_opd_id": dept_opd.id,
        "patient_1_id": pat_1.id,
        "patient_2_id": pat_2.id,
        "patient_3_id": pat_3.id,
        "appointment_1_id": appt_1.id,
        "resource_1_id": res_1.id,
        "medicine_item_1_id": med_1.id,
        "medicine_batch_1_id": batch_1.id,
        "alert_1_id": alert_1.id,
        "family_grant_1_id": grant_1.id,
    }


if __name__ == "__main__":
    with SessionLocal() as session:
        result = seed_demo_data(session)
        print("Seeded Medisphere synthetic demo data:", result)
