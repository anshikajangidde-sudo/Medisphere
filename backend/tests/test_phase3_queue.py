from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.time import utc_now
from app.modules.queue.models import QueueEntry
from tests.conftest import login_headers


def test_queue_checkin_estimate_calculation_and_recalculation(
    client: TestClient, seeded_data: dict[str, str]
):
    rec_headers = login_headers(client, "reception@medisphere.demo")
    pat1_headers = login_headers(client, "patient.ananya@medisphere.demo")
    pat2_headers = login_headers(client, "patient.vikram@medisphere.demo")
    doc1_headers = login_headers(client, "dr.mehta@medisphere.demo")

    # Check in appointment 1 (Ananya with Dr. Mehta)
    checkin_1 = client.post(
        "/api/v1/queue/check-in",
        headers=rec_headers,
        json={"appointment_id": seeded_data["appointment_1_id"]},
    )
    assert checkin_1.status_code == 201
    entry_1 = checkin_1.json()["data"]
    assert entry_1["queue_status"] == "Waiting"
    assert entry_1["latest_estimate"]["estimated_wait_minutes"] == 0
    assert entry_1["latest_estimate"]["is_approximate"] is True

    # Check in walk-in Patient 2 (Vikram) for Dr. Mehta -> 1 patient ahead -> 15 min estimate
    checkin_2 = client.post(
        "/api/v1/queue/check-in",
        headers=rec_headers,
        json={"patient_id": seeded_data["patient_2_id"], "provider_id": seeded_data["provider_1_id"]},
    )
    assert checkin_2.status_code == 201
    entry_2 = checkin_2.json()["data"]
    assert entry_2["latest_estimate"]["estimated_wait_minutes"] == 15

    # Patient 1 cannot view Patient 2's estimate
    assert (
        client.get(f"/api/v1/queue/estimates/{entry_2['id']}", headers=pat1_headers).status_code == 403
    )

    # Patient 2 can view their own estimate with timestamp & disclaimer
    est_2 = client.get(f"/api/v1/queue/estimates/{entry_2['id']}", headers=pat2_headers)
    assert est_2.status_code == 200
    assert est_2.json()["data"]["estimated_wait_minutes"] == 15
    assert "Approximate" in est_2.json()["data"]["disclaimer"]

    # Doctor calls and completes Patient 1 -> Patient 2's wait drops to 0
    call_resp = client.patch(
        f"/api/v1/queue/{entry_1['id']}/status",
        headers=doc1_headers,
        json={"queue_status": "InConsultation"},
    )
    assert call_resp.status_code == 200

    comp_resp = client.patch(
        f"/api/v1/queue/{entry_1['id']}/status",
        headers=doc1_headers,
        json={"queue_status": "Completed"},
    )
    assert comp_resp.status_code == 200

    est_2_after = client.get(f"/api/v1/queue/estimates/{entry_2['id']}", headers=pat2_headers)
    assert est_2_after.status_code == 200
    assert est_2_after.json()["data"]["estimated_wait_minutes"] == 0


def test_stale_queue_data_returns_unavailable_not_fabricated(
    client: TestClient, db_session: Session, seeded_data: dict[str, str]
):
    rec_headers = login_headers(client, "reception@medisphere.demo")
    checkin = client.post(
        "/api/v1/queue/check-in",
        headers=rec_headers,
        json={"patient_id": seeded_data["patient_2_id"], "provider_id": seeded_data["provider_1_id"]},
    )
    entry_id = checkin.json()["data"]["id"]

    # Simulate stale entry (updated 2 hours ago)
    db_entry = db_session.get(QueueEntry, entry_id)
    assert db_entry is not None
    db_entry.updated_at = utc_now() - timedelta(hours=2)
    db_session.commit()

    est_resp = client.get(f"/api/v1/queue/estimates/{entry_id}", headers=rec_headers)
    assert est_resp.status_code == 200
    est_data = est_resp.json()["data"]
    assert est_data["estimated_wait_minutes"] is None
    assert est_data["estimate_quality"] == "stale"


def test_patient_cannot_update_queue_status(client: TestClient, seeded_data: dict[str, str]):
    pat1_headers = login_headers(client, "patient.ananya@medisphere.demo")
    rec_headers = login_headers(client, "reception@medisphere.demo")

    checkin = client.post(
        "/api/v1/queue/check-in",
        headers=rec_headers,
        json={"appointment_id": seeded_data["appointment_1_id"]},
    )
    entry_id = checkin.json()["data"]["id"]

    forbidden = client.patch(
        f"/api/v1/queue/{entry_id}/status",
        headers=pat1_headers,
        json={"queue_status": "Completed"},
    )
    assert forbidden.status_code == 403
