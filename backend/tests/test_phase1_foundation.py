from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import login_headers


def test_health_endpoint(client: TestClient):
    from main import app as root_app

    assert root_app is not None
    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["status"] == "ok"
        assert body["data"]["service"] == "Medisphere"


def test_unauthenticated_requests_rejected(client: TestClient):
    for path in [
        "/api/v1/auth/me",
        "/api/v1/patients",
        "/api/v1/providers",
        "/api/v1/specialities",
        "/api/v1/users",
        "/api/v1/audit",
    ]:
        resp = client.get(path)
        assert resp.status_code == 401, f"Expected 401 on {path}, got {resp.status_code}"
        assert resp.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_login_me_and_logout_revokes_token(client: TestClient):
    headers = login_headers(client, "patient.ananya@medisphere.demo")
    me_resp = client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    profile = me_resp.json()["data"]
    assert profile["role"] == "patient"
    assert profile["patient_id"] is not None

    logout_resp = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["data"]["logged_out"] is True

    # Revoked token must no longer work
    after_logout = client.get("/api/v1/auth/me", headers=headers)
    assert after_logout.status_code == 401
    assert after_logout.json()["error"]["code"] == "TOKEN_REVOKED"


def test_invalid_login_rejected(client: TestClient):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "patient.ananya@medisphere.demo", "password": "wrong-password"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_patient_access_isolation_and_rbac(client: TestClient, seeded_data: dict[str, str]):
    pat_headers = login_headers(client, "patient.ananya@medisphere.demo")

    # Patient sees only their own record
    list_resp = client.get("/api/v1/patients", headers=pat_headers)
    assert list_resp.status_code == 200
    items = list_resp.json()["data"]
    assert len(items) == 1
    assert items[0]["id"] == seeded_data["patient_1_id"]

    # Patient cannot access another patient's record
    other_resp = client.get(f"/api/v1/patients/{seeded_data['patient_2_id']}", headers=pat_headers)
    assert other_resp.status_code == 403

    # Patient cannot create patients or view users/audit
    create_resp = client.post(
        "/api/v1/patients",
        headers=pat_headers,
        json={"patient_reference": "SYNTH-PAT-999", "display_name": "Unauthorized"},
    )
    assert create_resp.status_code == 403
    assert client.get("/api/v1/users", headers=pat_headers).status_code == 403
    assert client.get("/api/v1/audit", headers=pat_headers).status_code == 403


def test_resource_manager_cannot_view_patients(client: TestClient, seeded_data: dict[str, str]):
    rm_headers = login_headers(client, "resources@medisphere.demo")
    assert client.get("/api/v1/patients", headers=rm_headers).status_code == 403
    assert client.get(f"/api/v1/patients/{seeded_data['patient_1_id']}", headers=rm_headers).status_code == 403


def test_reception_can_create_and_view_patients(client: TestClient):
    rec_headers = login_headers(client, "reception@medisphere.demo")
    create_resp = client.post(
        "/api/v1/patients",
        headers=rec_headers,
        json={
            "patient_reference": "SYNTH-PAT-NEW",
            "display_name": "Kiran Patel (Demo)",
            "contact_details": "+91-000-000-0999",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()["data"]
    assert created["patient_reference"] == "SYNTH-PAT-NEW"

    get_resp = client.get(f"/api/v1/patients/{created['id']}", headers=rec_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["contact_details"] == "+91-000-000-0999"


def test_admin_limited_patient_view_and_user_role_audit(client: TestClient, seeded_data: dict[str, str]):
    admin_headers = login_headers(client, "admin@medisphere.demo")

    # Admin sees limited patient profile (no contact_details or dob)
    pat_resp = client.get(f"/api/v1/patients/{seeded_data['patient_1_id']}", headers=admin_headers)
    assert pat_resp.status_code == 200
    assert pat_resp.json()["data"]["contact_details"] is None

    # Admin updates a user's role and checks audit log
    new_user_resp = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": "staff.temp@medisphere.demo",
            "password": "TempUser!2026",
            "display_name": "Temp Staff",
            "role": "reception",
        },
    )
    assert new_user_resp.status_code == 201
    new_user_id = new_user_resp.json()["data"]["id"]

    patch_resp = client.patch(
        f"/api/v1/users/{new_user_id}/role",
        headers=admin_headers,
        json={"role": "nurse", "is_active": True},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["data"]["role"] == "nurse"

    audit_resp = client.get("/api/v1/audit?entity_type=user", headers=admin_headers)
    assert audit_resp.status_code == 200
    actions = [event["action"] for event in audit_resp.json()["data"]]
    assert "user.role_updated" in actions


def test_providers_specialities_and_availability_rbac(client: TestClient, seeded_data: dict[str, str]):
    pat_headers = login_headers(client, "patient.ananya@medisphere.demo")
    doc1_headers = login_headers(client, "dr.mehta@medisphere.demo")

    specs = client.get("/api/v1/specialities", headers=pat_headers)
    assert specs.status_code == 200
    assert len(specs.json()["data"]) >= 3

    provs = client.get("/api/v1/providers", headers=pat_headers)
    assert provs.status_code == 200
    assert len(provs.json()["data"]) >= 3

    start = datetime.now(UTC) + timedelta(days=5)
    end = start + timedelta(hours=2)

    # Patient cannot add provider availability
    forbidden = client.post(
        f"/api/v1/providers/{seeded_data['provider_1_id']}/availability",
        headers=pat_headers,
        json={"start_at": start.isoformat(), "end_at": end.isoformat(), "status": "Available"},
    )
    assert forbidden.status_code == 403

    # Doctor cannot add availability for another doctor
    other_doc = client.post(
        f"/api/v1/providers/{seeded_data['provider_2_id']}/availability",
        headers=doc1_headers,
        json={"start_at": start.isoformat(), "end_at": end.isoformat(), "status": "Available"},
    )
    assert other_doc.status_code == 403

    # Doctor can add availability for themselves
    own_doc = client.post(
        f"/api/v1/providers/{seeded_data['provider_1_id']}/availability",
        headers=doc1_headers,
        json={"start_at": start.isoformat(), "end_at": end.isoformat(), "status": "Available"},
    )
    assert own_doc.status_code == 201


def test_deterministic_seed_ids_across_independent_databases():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.db_models import Base
    from app.seed import seed_demo_data

    ids_per_run = []
    for _ in range(2):
        eng = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(bind=eng)
        SessionMaker = sessionmaker(bind=eng)
        with SessionMaker() as sess:
            ids_per_run.append(seed_demo_data(sess))
        Base.metadata.drop_all(bind=eng)

    assert ids_per_run[0] == ids_per_run[1]
