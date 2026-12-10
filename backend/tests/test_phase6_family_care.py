from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.family_access.models import FamilyAccessGrant
from tests.conftest import login_headers


def test_family_care_scoping_and_revocation_denies_access(client: TestClient, seeded_data: dict[str, str]):
    family_headers = login_headers(client, "family.priya@medisphere.demo")
    pat1_headers = login_headers(client, "patient.ananya@medisphere.demo")
    admin_headers = login_headers(client, "admin@medisphere.demo")

    # Family sees ONLY patient_1 (Ananya), never patient_2 (Vikram)
    fam_patients = client.get("/api/v1/family/patients", headers=family_headers)
    assert fam_patients.status_code == 200
    assert [p["patient_id"] for p in fam_patients.json()["data"]] == [seeded_data["patient_1_id"]]

    assert client.get(f"/api/v1/patients/{seeded_data['patient_1_id']}", headers=family_headers).status_code == 200
    assert client.get(f"/api/v1/patients/{seeded_data['patient_2_id']}", headers=family_headers).status_code == 403

    # Family can book an appointment for granted patient_1
    slot_start = datetime.now(UTC).replace(hour=11, minute=0, second=0, microsecond=0) + timedelta(days=1)
    book_resp = client.post(
        "/api/v1/appointments",
        headers=family_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": slot_start.isoformat(),
            "end_at": (slot_start + timedelta(minutes=30)).isoformat(),
        },
    )
    assert book_resp.status_code == 201

    # Family cannot book for ungranted patient_2
    assert (
        client.post(
            "/api/v1/appointments",
            headers=family_headers,
            json={
                "patient_id": seeded_data["patient_2_id"],
                "provider_id": seeded_data["provider_1_id"],
                "speciality_id": seeded_data["spec_general_id"],
                "start_at": (slot_start + timedelta(hours=1)).isoformat(),
                "end_at": (slot_start + timedelta(hours=1, minutes=30)).isoformat(),
            },
        ).status_code
        == 403
    )

    # Family cannot grant access to someone else
    assert (
        client.post(
            "/api/v1/family/access-grants",
            headers=family_headers,
            json={
                "patient_id": seeded_data["patient_1_id"],
                "family_email": "family.priya@medisphere.demo",
                "permissions": ["view_appointments"],
            },
        ).status_code
        == 403
    )

    # Patient revokes the grant -> immediate denial on subsequent requests
    revoke_resp = client.post(
        f"/api/v1/family/access-grants/{seeded_data['family_grant_1_id']}/revoke",
        headers=pat1_headers,
    )
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["data"]["status"] == "Revoked"

    assert client.get(f"/api/v1/patients/{seeded_data['patient_1_id']}", headers=family_headers).status_code == 403
    assert client.get("/api/v1/family/patients", headers=family_headers).json()["data"] == []
    assert client.get("/api/v1/appointments", headers=family_headers).json()["data"] == []

    # Audit log records revocation
    audit = client.get("/api/v1/audit?entity_type=family_access_grant", headers=admin_headers)
    assert any(ev["action"] == "family_grant.revoked" for ev in audit.json()["data"])


def test_expired_and_view_only_family_grants(client: TestClient, db_session: Session, seeded_data: dict[str, str]):
    pat2_headers = login_headers(client, "patient.vikram@medisphere.demo")
    family_headers = login_headers(client, "family.priya@medisphere.demo")

    # Patient 2 grants view-only access to Priya
    grant_resp = client.post(
        "/api/v1/family/access-grants",
        headers=pat2_headers,
        json={
            "patient_id": seeded_data["patient_2_id"],
            "family_email": "family.priya@medisphere.demo",
            "permissions": ["view_appointments"],
        },
    )
    assert grant_resp.status_code == 201
    grant_id = grant_resp.json()["data"]["id"]

    # Family can view patient_2 appointments, but CANNOT create appointments for patient_2
    appts = client.get("/api/v1/appointments", headers=family_headers)
    assert appts.status_code == 200
    assert any(a["patient_id"] == seeded_data["patient_2_id"] for a in appts.json()["data"])

    slot_start = datetime.now(UTC).replace(hour=15, minute=0, second=0, microsecond=0) + timedelta(days=1)
    denied_create = client.post(
        "/api/v1/appointments",
        headers=family_headers,
        json={
            "patient_id": seeded_data["patient_2_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": slot_start.isoformat(),
            "end_at": (slot_start + timedelta(minutes=30)).isoformat(),
        },
    )
    assert denied_create.status_code == 403

    # Expire the grant -> access is denied
    db_grant = db_session.get(FamilyAccessGrant, grant_id)
    assert db_grant is not None
    db_grant.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    db_session.commit()

    assert client.get(f"/api/v1/patients/{seeded_data['patient_2_id']}", headers=family_headers).status_code == 403


def test_manual_family_member_creation_and_grant_editing(client: TestClient, seeded_data: dict[str, str]):
    pat1_headers = login_headers(client, "patient.ananya@medisphere.demo")
    admin_headers = login_headers(client, "admin@medisphere.demo")

    # Cannot hijack a non-family user email
    hijack = client.post(
        "/api/v1/family/access-grants",
        headers=pat1_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "family_email": "dr.mehta@medisphere.demo",
            "family_name": "Attempted Hijack",
            "family_password": "Password123!",
            "permissions": ["view_appointments"],
        },
    )
    assert hijack.status_code == 400

    # Patient manually adds a brand-new family member who is not in seed data
    create_resp = client.post(
        "/api/v1/family/access-grants",
        headers=pat1_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "family_name": "Ramesh Rao",
            "family_email": "ramesh.rao@medisphere.demo",
            "family_password": "RameshPass!2026",
            "relationship_label": "Father",
            "permissions": ["view_appointments", "manage_appointments"],
        },
    )
    assert create_resp.status_code == 201
    grant = create_resp.json()["data"]
    grant_id = grant["id"]
    assert grant["family_user_name"] == "Ramesh Rao"
    assert grant["relationship_label"] == "Father"

    # New family member appears in /family/members and can sign in immediately
    members_resp = client.get("/api/v1/family/members", headers=pat1_headers)
    assert members_resp.status_code == 200
    assert any(m["email"] == "ramesh.rao@medisphere.demo" for m in members_resp.json()["data"])

    ramesh_headers = login_headers(client, "ramesh.rao@medisphere.demo", "RameshPass!2026")
    fam_patients = client.get("/api/v1/family/patients", headers=ramesh_headers)
    assert fam_patients.status_code == 200
    assert fam_patients.json()["data"][0]["patient_id"] == seeded_data["patient_1_id"]

    # Edit the grant to remove manage_appointments and update relationship & name
    edit_resp = client.patch(
        f"/api/v1/family/access-grants/{grant_id}",
        headers=pat1_headers,
        json={
            "family_name": "Ramesh K. Rao",
            "relationship_label": "Primary Caregiver",
            "permissions": ["view_appointments"],
        },
    )
    assert edit_resp.status_code == 200
    edited = edit_resp.json()["data"]
    assert edited["family_user_name"] == "Ramesh K. Rao"
    assert edited["relationship_label"] == "Primary Caregiver"
    assert edited["permissions"] == ["view_appointments"]

    # Edited permissions take effect immediately (booking now forbidden)
    slot_start = datetime.now(UTC).replace(hour=16, minute=0, second=0, microsecond=0) + timedelta(days=1)
    denied_book = client.post(
        "/api/v1/appointments",
        headers=ramesh_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": slot_start.isoformat(),
            "end_at": (slot_start + timedelta(minutes=30)).isoformat(),
        },
    )
    assert denied_book.status_code == 403

    audit = client.get("/api/v1/audit?entity_type=family_access_grant", headers=admin_headers)
    assert any(ev["action"] == "family_grant.updated" for ev in audit.json()["data"])
