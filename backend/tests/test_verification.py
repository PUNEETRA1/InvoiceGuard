"""Duplicate detection, Decimal amount verification, GST, and supplier check tests."""

from app.models import AuditLog, DuplicateAttempt


def test_exact_and_case_insensitive_duplicate_detection(
    app, client, finance_headers, supplier_ids
):
    payload = {
        "invoice_number": "INV-2026-DUP1",
        "supplier_id": supplier_ids["active"],
        "invoice_date": "2026-12-01",
        "due_date": "2026-12-31",
        "items": [{"description": "Hosting", "quantity": 1, "unit_price": 1000, "tax_rate": 18}],
        "auto_submit": True,
    }
    first = client.post("/api/v1/invoices", headers=finance_headers, json=payload)
    assert first.status_code == 201
    existing_id = first.get_json()["invoice"]["id"]

    # Exact duplicate
    dup_exact = client.post("/api/v1/invoices", headers=finance_headers, json=payload)
    assert dup_exact.status_code == 409
    assert dup_exact.get_json()["error"] == "Duplicate Invoice Detected"
    assert dup_exact.get_json()["existing_invoice"]["id"] == existing_id

    # Lowercase + whitespace duplicate
    payload_lower = dict(payload, invoice_number="   inv-2026-dup1  ")
    dup_case = client.post("/api/v1/invoices", headers=finance_headers, json=payload_lower)
    assert dup_case.status_code == 409
    assert dup_case.get_json()["duplicate"] is True

    # Verify duplicate attempts and audit logs persisted
    with app.app_context():
        assert DuplicateAttempt.query.count() == 2
        dup_logs = AuditLog.query.filter_by(action="DUPLICATE_INVOICE_ATTEMPT").count()
        assert dup_logs == 2


def test_same_invoice_number_allowed_for_different_supplier(client, finance_headers, supplier_ids):
    base = {
        "invoice_number": "INV-SHARED-99",
        "invoice_date": "2026-12-01",
        "due_date": "2026-12-31",
        "items": [{"description": "Service", "quantity": 1, "unit_price": 500, "tax_rate": 18}],
    }
    r1 = client.post("/api/v1/invoices", headers=finance_headers, json=dict(base, supplier_id=supplier_ids["active"]))
    r2 = client.post("/api/v1/invoices", headers=finance_headers, json=dict(base, supplier_id=supplier_ids["second"]))
    assert r1.status_code == 201
    assert r2.status_code == 201


def test_amount_verification_mismatch_flagged(client, finance_headers, supplier_ids):
    resp = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-MISMATCH-01",
            "supplier_id": supplier_ids["active"],
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "items": [{"description": "Widget", "quantity": 3, "unit_price": 100, "tax_rate": 18}],
            # Calculated = 300 + 54 = 354.00; submitted wrong total = 400.00
            "submitted_grand_total": 400.00,
            "auto_submit": True,
        },
    )
    assert resp.status_code == 201
    inv = resp.get_json()["invoice"]
    assert inv["status"] == "Needs Review"
    amt_check = next(r for r in inv["verification_results"] if r["check_type"] == "amount_verification")
    assert amt_check["result_status"] == "Requires Manual Review"
    assert "Amount Mismatch" in amt_check["message"]


def test_decimal_rounding_round_half_up(client, finance_headers, supplier_ids):
    # 3 * 33.33 = 99.99; tax @ 18% = 17.9982 -> ROUND_HALF_UP = 18.00; grand = 117.99
    resp = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-ROUND-01",
            "supplier_id": supplier_ids["active"],
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "items": [{"description": "Micro unit", "quantity": 3, "unit_price": "33.33", "tax_rate": "18"}],
            "submitted_grand_total": "117.99",
            "auto_submit": True,
        },
    )
    assert resp.status_code == 201
    inv = resp.get_json()["invoice"]
    assert inv["subtotal"] == 99.99
    assert inv["tax_amount"] == 18.00
    assert inv["grand_total"] == 117.99
    assert inv["status"] == "Pending Approval"
