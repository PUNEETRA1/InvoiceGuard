"""Invoice creation, validation, and line item calculation tests."""


def test_create_valid_invoice_multiple_items(client, finance_headers, supplier_ids):
    resp = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-2026-500",
            "supplier_id": supplier_ids["active"],
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "currency": "INR",
            "description": "Office equipment batch",
            "items": [
                {"description": "Laptop", "quantity": 2, "unit_price": 50000, "tax_rate": 18},
                {"description": "Mouse", "quantity": 5, "unit_price": 800, "tax_rate": 12},
            ],
            "auto_submit": True,
        },
    )
    assert resp.status_code == 201
    inv = resp.get_json()["invoice"]
    # Subtotal = 100000 + 4000 = 104000
    # Tax = 18000 + 480 = 18480
    # Grand = 122480
    assert inv["subtotal"] == 104000.0
    assert inv["tax_amount"] == 18480.0
    assert inv["grand_total"] == 122480.0
    assert inv["status"] == "Pending Approval"
    assert len(inv["items"]) == 2


def test_missing_required_details(client, finance_headers):
    resp = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={"invoice_number": "", "items": []},
    )
    assert resp.status_code == 400
    assert "details" in resp.get_json()


def test_invalid_quantity_and_unit_price(client, finance_headers, supplier_ids):
    resp = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-BAD-QTY",
            "supplier_id": supplier_ids["active"],
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "items": [
                {"description": "Zero qty", "quantity": 0, "unit_price": 100, "tax_rate": 18},
                {"description": "Negative price", "quantity": 1, "unit_price": -50, "tax_rate": 18},
            ],
        },
    )
    assert resp.status_code == 400
    details = " ".join(resp.get_json()["details"])
    assert "quantity" in details.lower()
    assert "non-negative" in details.lower()
