"""Supplier management API tests."""


def test_create_and_update_supplier(client, admin_headers):
    create_resp = client.post(
        "/api/v1/suppliers",
        headers=admin_headers,
        json={
            "supplier_name": "Gamma Logistics",
            "company_name": "Gamma Logistics Pvt. Ltd.",
            "email": "billing@gamma.local",
            "phone": "+91-9800011122",
            "address": "14 Industrial Estate, Pune",
            "gstin": "27AABCG1234K1Z9",
        },
    )
    assert create_resp.status_code == 201
    sup_id = create_resp.get_json()["supplier"]["id"]

    update_resp = client.put(
        f"/api/v1/suppliers/{sup_id}",
        headers=admin_headers,
        json={"supplier_name": "Gamma Express Logistics"},
    )
    assert update_resp.status_code == 200
    assert update_resp.get_json()["supplier"]["supplier_name"] == "Gamma Express Logistics"


def test_invalid_supplier_input(client, admin_headers):
    resp = client.post(
        "/api/v1/suppliers",
        headers=admin_headers,
        json={
            "supplier_name": "",
            "email": "not-an-email",
            "phone": "12",
            "address": "",
            "gstin": "BADGST",
        },
    )
    assert resp.status_code == 400
    details = resp.get_json()["details"]
    assert len(details) >= 4


def test_deactivate_supplier_blocks_verification(client, admin_headers, finance_headers, supplier_ids):
    sup_id = supplier_ids["active"]
    toggle = client.patch(
        f"/api/v1/suppliers/{sup_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert toggle.status_code == 200
    assert toggle.get_json()["supplier"]["is_active"] is False

    inv_resp = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-DEACT-01",
            "supplier_id": sup_id,
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "items": [{"description": "Item A", "quantity": 1, "unit_price": 100, "tax_rate": 18}],
            "auto_submit": True,
        },
    )
    assert inv_resp.status_code == 201
    inv = inv_resp.get_json()["invoice"]
    assert inv["status"] == "Needs Review"
    sup_check = next(r for r in inv["verification_results"] if r["check_type"] == "supplier_verification")
    assert sup_check["result_status"] == "Failed"
    assert "Supplier Verification Failed" in sup_check["message"]
