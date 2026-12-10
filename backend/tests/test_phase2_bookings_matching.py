from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.modules.providers.models import Provider
from tests.conftest import login_headers


def test_smart_doctor_match_constraints_and_ranking(
    client: TestClient, db_session: Session, seeded_data: dict[str, str]
):
    pat_headers = login_headers(client, "patient.ananya@medisphere.demo")

    # Deactivate provider_4 temporarily? First verify both General Medicine providers match and rank by preference
    start = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=1)
    end = start + timedelta(hours=8)

    resp = client.post(
        "/api/v1/doctor-matches",
        headers=pat_headers,
        json={
            "speciality_id": seeded_data["spec_general_id"],
            "preferred_time_range": {"start": start.isoformat(), "end": end.isoformat()},
            "preferences": {"preferred_language": "Kannada", "preferred_location": None},
            "slot_duration_minutes": 30,
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "safety_notice" in data
    matches = data["matches"]
    # Only General Medicine providers (prov_1 and prov_4), never Cardiology (prov_2)
    matched_ids = [m["provider_id"] for m in matches]
    assert seeded_data["provider_2_id"] not in matched_ids
    assert matched_ids[0] == seeded_data["provider_4_id"]
    assert any("Kannada" in reason for reason in matches[0]["reasons"])

    # Now prefer OPD Wing A -> prov_1 ranks first
    resp2 = client.post(
        "/api/v1/doctor-matches",
        headers=pat_headers,
        json={
            "speciality_id": seeded_data["spec_general_id"],
            "preferred_time_range": {"start": start.isoformat(), "end": end.isoformat()},
            "preferences": {"preferred_language": "Hindi", "preferred_location": "OPD Wing A"},
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["data"]["matches"][0]["provider_id"] == seeded_data["provider_1_id"]

    # Inactive provider must be excluded
    prov4 = db_session.get(Provider, seeded_data["provider_4_id"])
    assert prov4 is not None
    prov4.is_active = False
    db_session.commit()

    resp3 = client.post(
        "/api/v1/doctor-matches",
        headers=pat_headers,
        json={
            "speciality_id": seeded_data["spec_general_id"],
            "preferred_time_range": {"start": start.isoformat(), "end": end.isoformat()},
        },
    )
    assert resp3.status_code == 200
    assert all(m["provider_id"] != seeded_data["provider_4_id"] for m in resp3.json()["data"]["matches"])


def test_booking_conflict_and_cancellation_frees_slot(client: TestClient, seeded_data: dict[str, str]):
    pat1_headers = login_headers(client, "patient.ananya@medisphere.demo")
    pat2_headers = login_headers(client, "patient.vikram@medisphere.demo")

    slot_start = (
        datetime.now(timezone.utc).replace(hour=13, minute=0, second=0, microsecond=0) + timedelta(days=1)
    )
    slot_end = slot_start + timedelta(minutes=30)

    # Patient 1 cannot book for Patient 2
    forbidden = client.post(
        "/api/v1/appointments",
        headers=pat1_headers,
        json={
            "patient_id": seeded_data["patient_2_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": slot_start.isoformat(),
            "end_at": slot_end.isoformat(),
        },
    )
    assert forbidden.status_code == 403

    # Patient 1 creates valid booking
    created_resp = client.post(
        "/api/v1/appointments",
        headers=pat1_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": slot_start.isoformat(),
            "end_at": slot_end.isoformat(),
            "reason": "Annual checkup",
        },
    )
    assert created_resp.status_code == 201
    appt_id = created_resp.json()["data"]["id"]

    # Overlapping slot for same provider is rejected with 409
    conflict_resp = client.post(
        "/api/v1/appointments",
        headers=pat2_headers,
        json={
            "patient_id": seeded_data["patient_2_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": (slot_start + timedelta(minutes=15)).isoformat(),
            "end_at": (slot_end + timedelta(minutes=15)).isoformat(),
        },
    )
    assert conflict_resp.status_code == 409
    assert conflict_resp.json()["error"]["code"] == "SLOT_CONFLICT"

    # Cancel frees the slot
    cancel_resp = client.post(f"/api/v1/appointments/{appt_id}/cancel", headers=pat1_headers)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["data"]["status"] == "Cancelled"

    # Now Patient 2 can book the exact same slot
    rebook_resp = client.post(
        "/api/v1/appointments",
        headers=pat2_headers,
        json={
            "patient_id": seeded_data["patient_2_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": slot_start.isoformat(),
            "end_at": slot_end.isoformat(),
        },
    )
    assert rebook_resp.status_code == 201


def test_booking_outside_availability_and_speciality_mismatch(client: TestClient, seeded_data: dict[str, str]):
    rec_headers = login_headers(client, "reception@medisphere.demo")
    night_start = (
        datetime.now(timezone.utc).replace(hour=23, minute=0, second=0, microsecond=0) + timedelta(days=1)
    )
    night_end = night_start + timedelta(minutes=30)

    outside_resp = client.post(
        "/api/v1/appointments",
        headers=rec_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_general_id"],
            "start_at": night_start.isoformat(),
            "end_at": night_end.isoformat(),
        },
    )
    assert outside_resp.status_code == 409
    assert outside_resp.json()["error"]["code"] == "SLOT_OUTSIDE_AVAILABILITY"

    valid_start = (
        datetime.now(timezone.utc).replace(hour=14, minute=0, second=0, microsecond=0) + timedelta(days=1)
    )
    mismatch_resp = client.post(
        "/api/v1/appointments",
        headers=rec_headers,
        json={
            "patient_id": seeded_data["patient_1_id"],
            "provider_id": seeded_data["provider_1_id"],
            "speciality_id": seeded_data["spec_cardio_id"],
            "start_at": valid_start.isoformat(),
            "end_at": (valid_start + timedelta(minutes=30)).isoformat(),
        },
    )
    assert mismatch_resp.status_code == 400
    assert mismatch_resp.json()["error"]["code"] == "SPECIALITY_MISMATCH"
