"""Authentication and role-based access control tests."""


def test_health_endpoint(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_valid_login_and_me(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.local", "password": "AdminPass123"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "access_token" in data
    assert data["user"]["role"] == "admin"

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["user"]["email"] == "admin@test.local"


def test_invalid_password(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.local", "password": "WrongPassword!"},
    )
    assert resp.status_code == 401
    assert "Invalid email or password" in resp.get_json()["error"]


def test_unauthorized_access_blocked(client):
    assert client.get("/api/v1/invoices").status_code == 401
    assert client.get("/api/v1/suppliers").status_code == 401
    assert client.get("/api/v1/users").status_code == 401
    assert client.get("/api/v1/audit-logs").status_code == 401


def test_role_permissions_enforced(client, admin_headers, finance_headers, approver_headers):
    # Finance and approver cannot manage users or view audit logs
    assert client.get("/api/v1/users", headers=finance_headers).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=finance_headers).status_code == 403
    assert client.get("/api/v1/users", headers=approver_headers).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=approver_headers).status_code == 403
    assert client.get("/api/v1/approvals/pending", headers=finance_headers).status_code == 403

    # Admin can access both
    assert client.get("/api/v1/users", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=admin_headers).status_code == 200


def test_logout_revokes_token(client):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "finance@test.local", "password": "FinancePass123"},
    )
    headers = {"Authorization": f"Bearer {login.get_json()['access_token']}"}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
