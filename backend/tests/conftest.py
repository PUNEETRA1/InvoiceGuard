# pyrefly: ignore-errors[unexpected-keyword]

import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.models import Supplier, User, db  # noqa: E402
from app.routes.auth import REVOKED_JTIS  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    REVOKED_JTIS.clear()
    db_file = tmp_path / "test_invoiceguard.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    os.environ["FLASK_ENV"] = "testing"
    flask_app = create_app(
        "testing",
        config_override={
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
            "UPLOAD_FOLDER": str(upload_dir),
            "TESTING": True,
        },
    )

    with flask_app.app_context():
        db.drop_all()
        db.create_all()

        admin = User(name="Test Admin", email="admin@test.local", role="admin", is_active=True)
        admin.set_password("AdminPass123")
        finance = User(name="Test Finance", email="finance@test.local", role="finance", is_active=True)
        finance.set_password("FinancePass123")
        approver = User(name="Test Approver", email="approver@test.local", role="approver", is_active=True)
        approver.set_password("ApproverPass123")

        sup_active = Supplier(
            supplier_code="SUP-1001",
            supplier_name="Active Vendor Ltd",
            email="active@vendor.local",
            phone="+91-0076543210",
            address="10 MG Road, Bengaluru",
            gstin="29AABCA1234F1Z5",
            is_active=True,
        )
        sup_second = Supplier(
            supplier_code="SUP-1002",
            supplier_name="Second Vendor Ltd",
            email="second@vendor.local",
            phone="+91-0176543211",
            address="20 Park Street, Kolkata",
            is_active=True,
        )
        sup_inactive = Supplier(
            supplier_code="SUP-1003",
            supplier_name="Inactive Vendor Ltd",
            email="inactive@vendor.local",
            phone="+91-0006543212",
            address="30 Ring Road, Delhi",
            is_active=False,
        )

        db.session.add_all([admin, finance, approver, sup_active, sup_second, sup_inactive])
        db.session.commit()

        yield flask_app

        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login_and_get_headers(client, email: str, password: str) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed: {resp.get_json()}"
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client):
    return login_and_get_headers(client, "admin@test.local", "AdminPass123")


@pytest.fixture()
def finance_headers(client):
    return login_and_get_headers(client, "finance@test.local", "FinancePass123")


@pytest.fixture()
def approver_headers(client):
    return login_and_get_headers(client, "approver@test.local", "ApproverPass123")


@pytest.fixture()
def supplier_ids(app):
    with app.app_context():
        return {
            "active": Supplier.query.filter_by(supplier_code="SUP-1001").first().id,
            "second": Supplier.query.filter_by(supplier_code="SUP-1002").first().id,
            "inactive": Supplier.query.filter_by(supplier_code="SUP-1003").first().id,
        }
