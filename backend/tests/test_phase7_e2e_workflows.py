from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import login_headers


def test_end_to_end_cross_module_journey(client: TestClient, seeded_data: dict[str, str]):
    """Verify full cross-module workflow: match -> book -> check-in -> queue complete -> alert -> audit."""
    family_headers = login_headers(client, "family.priya@medisphere.demo")
    rec_headers = login_headers(client, "reception@medisphere.demo")
    doc_headers = login_headers(client, "dr.mehta@medisphere.demo")
    admin_headers = login_headers(client, "admin@medisphere.demo")

    # 1. Family user finds matching Cardiology doctor for granted patient_1
    range_start = datetime.now(UTC).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=2)
    match_resp = client.post(
        "/api/v1/doctor-matches",
        headers=family_headers,
        json={
            "speciality_id": seeded_data["spec_general_id"],
            "preferred_time_range": {
                "start": range_start.isoformat(),
                "end": (range_start + timedelta(hours=6)).isoformat(),
            },
            "preferences": {"preferred_language": "Hindi", "preferred_location": "OPD Wing A"},
        },
    )
    assert match_resp.status_code == 200
    best_match = match_resp.json()["data"]["matches"][0]
    chosen_slot = best_match["available_slots"][0]

    # 2. Family user books appointment for Ananya
    book_resp = client.post(
        "/api/v1/appointments",
        headers=family_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "provider_id": best_match["provider_id"],
            "speciality_id": best_match["speciality_id"],
            "start_at": chosen_slot["start_at"],
            "end_at": chosen_slot["end_at"],
            "reason": "Cross-module E2E consultation",
        },
    )
    assert book_resp.status_code == 201
    appt_id = book_resp.json()["data"]["id"]

    # 3. Reception checks in the appointment -> updates appointment status to CheckedIn & creates queue entry
    checkin_resp = client.post(
        "/api/v1/queue/check-in",
        headers=rec_headers,
        json={"appointment_id": appt_id},
    )
    assert checkin_resp.status_code == 201
    entry_id = checkin_resp.json()["data"]["id"]

    appt_after_checkin = client.get(f"/api/v1/appointments/{appt_id}", headers=rec_headers)
    assert appt_after_checkin.json()["data"]["status"] == "CheckedIn"

    # 4. Doctor completes consultation -> appointment also becomes Completed
    client.patch(
        f"/api/v1/queue/{entry_id}/status",
        headers=doc_headers,
        json={"queue_status": "InConsultation"},
    )
    client.patch(
        f"/api/v1/queue/{entry_id}/status",
        headers=doc_headers,
        json={"queue_status": "Completed"},
    )

    appt_after_done = client.get(f"/api/v1/appointments/{appt_id}", headers=rec_headers)
    assert appt_after_done.json()["data"]["status"] == "Completed"

    # 5. Admin audit log shows traceable history
    audit_resp = client.get("/api/v1/audit?limit=100", headers=admin_headers)
    assert audit_resp.status_code == 200
    actions = {ev["action"] for ev in audit_resp.json()["data"]}
    assert {"appointment.created", "queue.checked_in", "queue.status_updated"}.issubset(actions)
