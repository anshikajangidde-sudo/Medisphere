from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.modules.family_access.models import FamilyAccessGrant
from tests.conftest import login_headers


def test_family_care_scoping_and_revocation_denies_access(
    client: TestClient, seeded_data: dict[str, str]
):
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
    slot_start = datetime.now(timezone.utc).replace(hour=11, minute=0, second=0, microsecond=0) + timedelta(days=1)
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


def test_expired_and_view_only_family_grants(
    client: TestClient, db_session: Session, seeded_data: dict[str, str]
):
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

    slot_start = datetime.now(timezone.utc).replace(hour=15, minute=0, second=0, microsecond=0) + timedelta(days=1)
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
    db_grant.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    assert client.get(f"/api/v1/patients/{seeded_data['patient_2_id']}", headers=family_headers).status_code == 403
