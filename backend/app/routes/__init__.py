"""API blueprint registration for InvoiceGuard."""

from flask import Blueprint, Flask, jsonify

from .auth import auth_bp
from .users import users_bp
from .suppliers import suppliers_bp
from .invoices import invoices_bp
from .verification import verification_bp
from .approvals import approvals_bp
from .reports import reports_bp
from .audit_logs import audit_logs_bp

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok", "service": "InvoiceGuard API", "version": "1.0.0"}), 200


def register_blueprints(app: Flask) -> None:
    prefix = "/api/v1"
    app.register_blueprint(health_bp, url_prefix=prefix)
    app.register_blueprint(auth_bp, url_prefix=f"{prefix}/auth")
    app.register_blueprint(users_bp, url_prefix=f"{prefix}/users")
    app.register_blueprint(suppliers_bp, url_prefix=f"{prefix}/suppliers")
    app.register_blueprint(invoices_bp, url_prefix=f"{prefix}/invoices")
    app.register_blueprint(verification_bp, url_prefix=f"{prefix}/invoices")
    app.register_blueprint(approvals_bp, url_prefix=prefix)
    app.register_blueprint(reports_bp, url_prefix=f"{prefix}/reports")
    app.register_blueprint(audit_logs_bp, url_prefix=f"{prefix}/audit-logs")
