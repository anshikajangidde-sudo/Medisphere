from fastapi.testclient import TestClient

from tests.conftest import login_headers


def test_emergency_alert_lifecycle_and_clinical_rbac(client: TestClient, seeded_data: dict[str, str]):
    pat_headers = login_headers(client, "patient.ananya@medisphere.demo")
    rec_headers = login_headers(client, "reception@medisphere.demo")
    nurse_headers = login_headers(client, "nurse@medisphere.demo")
    doc_headers = login_headers(client, "dr.mehta@medisphere.demo")
    rm_headers = login_headers(client, "resources@medisphere.demo")
    admin_headers = login_headers(client, "admin@medisphere.demo")

    # Resource manager cannot submit or view alerts
    assert client.get("/api/v1/alerts", headers=rm_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/alerts",
            headers=rm_headers,
            json={"source_area": "OPD", "summary": "Blocked test"},
        ).status_code
        == 403
    )

    # Reception submits OT alert -> routed to OT Clinical Review Queue
    create_resp = client.post(
        "/api/v1/alerts",
        headers=rec_headers,
        json={
            "patient_id": seeded_data["patient_2_id"],
            "source_area": "OT",
            "summary": "OT pre-op coordination escalation request (synthetic)",
            "priority_label": "Urgent",
        },
    )
    assert create_resp.status_code == 201
    alert = create_resp.json()["data"]
    assert alert["review_queue"] == "OT Clinical Review Queue"
    assert alert["status"] == "New"
    assert alert["is_clinically_assessed"] is False
    alert_id = alert["id"]

    # Reception cannot acknowledge or resolve clinical alerts
    assert client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=rec_headers).status_code == 403
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/resolve",
            headers=rec_headers,
            json={"resolution_note": "Attempted non-clinical close"},
        ).status_code
        == 403
    )

    # Invalid transition: cannot resolve directly from New without acknowledgement
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/resolve",
            headers=doc_headers,
            json={"resolution_note": "Skip ack"},
        ).status_code
        == 400
    )

    # Nurse acknowledges -> Doctor resolves with clinical note
    ack_resp = client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=nurse_headers)
    assert ack_resp.status_code == 200
    assert ack_resp.json()["data"]["status"] == "Acknowledged"

    resolve_resp = client.post(
        f"/api/v1/alerts/{alert_id}/resolve",
        headers=doc_headers,
        json={"resolution_note": "Reviewed by on-duty clinician; patient stabilised."},
    )
    assert resolve_resp.status_code == 200
    resolved = resolve_resp.json()["data"]
    assert resolved["status"] == "Resolved"
    assert resolved["is_clinically_assessed"] is True
    assert resolved["resolution_note"] == "Reviewed by on-duty clinician; patient stabilised."

    # Non-clinical roles (reception/patient) do not see clinical resolution_note
    rec_detail = client.get(f"/api/v1/alerts/{alert_id}", headers=rec_headers)
    assert rec_detail.status_code == 200
    assert rec_detail.json()["data"]["resolution_note"] is None

    # Patient 1 cannot see Patient 2's alert
    assert client.get(f"/api/v1/alerts/{alert_id}", headers=pat_headers).status_code == 403

    # Audit log contains submission, acknowledgement, and resolution
    audit = client.get("/api/v1/audit?entity_type=emergency_alert", headers=admin_headers)
    actions = {ev["action"] for ev in audit.json()["data"]}
    assert {"alert.submitted", "alert.acknowledged", "alert.resolved"}.issubset(actions)
