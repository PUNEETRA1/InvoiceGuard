"""Invoice approval workflow, segregation of duties, and transition tests."""


def _create_pending_invoice(client, headers, supplier_id, number="INV-APP-01"):
    resp = client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "invoice_number": number,
            "supplier_id": supplier_id,
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "items": [{"description": "Consulting", "quantity": 2, "unit_price": 2500, "tax_rate": 18}],
            "auto_submit": True,
        },
    )
    assert resp.status_code == 201
    return resp.get_json()["invoice"]["id"]


def test_valid_approval_and_mark_paid(client, admin_headers, finance_headers, approver_headers, supplier_ids):
    inv_id = _create_pending_invoice(client, finance_headers, supplier_ids["active"], "INV-APP-OK")

    approve_resp = client.post(
        f"/api/v1/invoices/{inv_id}/approve",
        headers=approver_headers,
        json={"comments": "All checks verified."},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.get_json()["invoice"]["status"] == "Approved"

    # Cannot approve again
    again = client.post(f"/api/v1/invoices/{inv_id}/approve", headers=approver_headers, json={})
    assert again.status_code == 400

    # Admin marks as paid (demo)
    paid = client.post(
        f"/api/v1/invoices/{inv_id}/mark-paid",
        headers=admin_headers,
        json={"reference": "DEMO-REF-1"},
    )
    assert paid.status_code == 200
    assert paid.get_json()["invoice"]["status"] == "Paid"


def test_reject_requires_reason(client, finance_headers, approver_headers, supplier_ids):
    inv_id = _create_pending_invoice(client, finance_headers, supplier_ids["active"], "INV-REJ-01")

    no_reason = client.post(
        f"/api/v1/invoices/{inv_id}/reject",
        headers=approver_headers,
        json={"reason": "   "},
    )
    assert no_reason.status_code == 400

    with_reason = client.post(
        f"/api/v1/invoices/{inv_id}/reject",
        headers=approver_headers,
        json={"reason": "PO budget exceeded."},
    )
    assert with_reason.status_code == 200
    assert with_reason.get_json()["invoice"]["status"] == "Rejected"


def test_approver_cannot_approve_own_invoice(client, admin_headers, supplier_ids):
    # Admin creates and submits an invoice, then tries to self-approve
    inv_id = _create_pending_invoice(client, admin_headers, supplier_ids["active"], "INV-SELF-01")

    self_approve = client.post(
        f"/api/v1/invoices/{inv_id}/approve",
        headers=admin_headers,
        json={"comments": "Self approving"},
    )
    assert self_approve.status_code == 403
    assert "cannot approve" in self_approve.get_json()["error"].lower()


def test_manual_override_requires_reason(client, finance_headers, approver_headers, supplier_ids):
    resp = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-OVR-01",
            "supplier_id": supplier_ids["active"],
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "items": [{"description": "Fee", "quantity": 1, "unit_price": 1000, "tax_rate": 18}],
            "submitted_grand_total": 1200,
            "auto_submit": True,
        },
    )
    inv_id = resp.get_json()["invoice"]["id"]
    assert resp.get_json()["invoice"]["status"] == "Needs Review"

    # Without override
    assert client.post(f"/api/v1/invoices/{inv_id}/approve", headers=approver_headers, json={}).status_code == 400
    # Override without reason
    assert (
        client.post(
            f"/api/v1/invoices/{inv_id}/approve",
            headers=approver_headers,
            json={"override": True, "comments": ""},
        ).status_code
        == 400
    )
    # Override with reason succeeds
    ok = client.post(
        f"/api/v1/invoices/{inv_id}/approve",
        headers=approver_headers,
        json={"override": True, "comments": "Verified rounding fee difference with supplier."},
    )
    assert ok.status_code == 200
    assert ok.get_json()["invoice"]["status"] == "Approved"
    assert ok.get_json()["approval"]["is_override"] is True
