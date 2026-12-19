"""Dashboard metrics, invoice filtering, and CSV export report tests."""


def test_reports_dashboard_and_csv_export(client, admin_headers, finance_headers, approver_headers, supplier_ids):
    r1 = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-REP-01",
            "supplier_id": supplier_ids["active"],
            "invoice_date": "2026-11-15",
            "due_date": "2026-12-15",
            "items": [{"description": "Server", "quantity": 1, "unit_price": 10000, "tax_rate": 18}],
            "auto_submit": True,
        },
    )
    inv1_id = r1.get_json()["invoice"]["id"]
    client.post(f"/api/v1/invoices/{inv1_id}/approve", headers=approver_headers, json={"comments": "OK"})

    r2 = client.post(
        "/api/v1/invoices",
        headers=finance_headers,
        json={
            "invoice_number": "INV-REP-02",
            "supplier_id": supplier_ids["second"],
            "invoice_date": "2026-12-10",
            "due_date": "2027-01-10",
            "items": [{"description": "Desk", "quantity": 2, "unit_price": 5000, "tax_rate": 18}],
            "auto_submit": True,
        },
    )
    assert r2.status_code == 201

    dash = client.get("/api/v1/reports/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    kpis = dash.get_json()["kpis"]
    assert kpis["total_invoices"] == 2
    assert kpis["approved_invoices"] == 1
    assert kpis["pending_approvals"] == 1
    assert kpis["total_invoice_value"] == 23600.0

    # Date & status filter
    filtered = client.get(
        "/api/v1/reports/invoices?status=Approved&start_date=2026-11-01&end_date=2026-11-30",
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    assert filtered.get_json()["total"] == 1
    assert filtered.get_json()["invoices"][0]["invoice_number"] == "INV-REP-01"

    # CSV export
    csv_resp = client.get("/api/v1/reports/invoices?format=csv", headers=admin_headers)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    body = csv_resp.data.decode("utf-8")
    assert "INV-REP-01" in body
    assert "INV-REP-02" in body
    assert "Grand Total" in body
