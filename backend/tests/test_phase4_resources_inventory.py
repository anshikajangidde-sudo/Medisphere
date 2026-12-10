from fastapi.testclient import TestClient

from tests.conftest import login_headers


def test_resources_rbac_and_audited_updates(client: TestClient, seeded_data: dict[str, str]):
    pat_headers = login_headers(client, "patient.ananya@medisphere.demo")
    rm_headers = login_headers(client, "resources@medisphere.demo")
    admin_headers = login_headers(client, "admin@medisphere.demo")

    # Patients cannot view or edit hospital resources
    assert client.get("/api/v1/resources", headers=pat_headers).status_code == 403
    assert client.get("/api/v1/staff/availability", headers=pat_headers).status_code == 403

    # Resource manager can create and update a bed
    created = client.post(
        "/api/v1/resources",
        headers=rm_headers,
        json={
            "resource_type": "bed",
            "name_or_code": "OPD-BED-99",
            "department_id": seeded_data["dept_opd_id"],
            "status": "Available",
            "location": "OPD Bay 3",
        },
    )
    assert created.status_code == 201
    res_id = created.json()["data"]["id"]

    updated = client.patch(
        f"/api/v1/resources/{res_id}",
        headers=rm_headers,
        json={"status": "Maintenance"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["status"] == "Maintenance"

    audit = client.get("/api/v1/audit?entity_type=resource", headers=admin_headers)
    assert any(ev["action"] == "resource.status_updated" for ev in audit.json()["data"])


def test_inventory_atomic_transactions_prevent_negative_stock(
    client: TestClient, seeded_data: dict[str, str]
):
    pat_headers = login_headers(client, "patient.ananya@medisphere.demo")
    rm_headers = login_headers(client, "resources@medisphere.demo")
    doc_headers = login_headers(client, "dr.mehta@medisphere.demo")

    assert client.get("/api/v1/inventory/items", headers=pat_headers).status_code == 403

    items_resp = client.get("/api/v1/inventory/items", headers=rm_headers)
    assert items_resp.status_code == 200
    items = items_resp.json()["data"]
    amox = next(i for i in items if "Amoxicillin" in i["item_name"])
    assert amox["is_low_stock"] is True
    assert amox["has_expiring_soon"] is True

    # Doctor cannot adjust stock (403)
    forbidden_adj = client.post(
        "/api/v1/inventory/transactions",
        headers=doc_headers,
        json={
            "medicine_batch_id": seeded_data["medicine_batch_1_id"],
            "change_quantity": -10,
            "reason": "Unauthorized check",
        },
    )
    assert forbidden_adj.status_code == 403

    # Attempting to reduce below 0 is rejected
    neg_resp = client.post(
        "/api/v1/inventory/transactions",
        headers=rm_headers,
        json={
            "medicine_batch_id": seeded_data["medicine_batch_1_id"],
            "change_quantity": -500,
            "reason": "Over-deduction test",
        },
    )
    assert neg_resp.status_code == 400
    assert neg_resp.json()["error"]["code"] == "NEGATIVE_STOCK_FORBIDDEN"

    # Valid stock adjustment updates quantity and triggers low-stock flag when <= 50
    valid_adj = client.post(
        "/api/v1/inventory/transactions",
        headers=rm_headers,
        json={
            "medicine_batch_id": seeded_data["medicine_batch_1_id"],
            "change_quantity": -80,
            "reason": "Ward replenishment transfer",
        },
    )
    assert valid_adj.status_code == 201
    assert valid_adj.json()["data"]["resulting_quantity"] == 40

    item_after = client.get(
        f"/api/v1/inventory/items/{seeded_data['medicine_item_1_id']}", headers=rm_headers
    )
    assert item_after.status_code == 200
    assert item_after.json()["data"]["total_quantity"] == 40
    assert item_after.json()["data"]["is_low_stock"] is True
