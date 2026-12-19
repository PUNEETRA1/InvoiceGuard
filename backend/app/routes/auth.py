"""Authentication routes with login rate limiting and token revocation."""

import time
from collections import defaultdict, deque

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt

from ..models import SystemSetting, User, db
from ..utils.decorators import get_current_user, jwt_required_active, log_audit

auth_bp = Blueprint("auth", __name__)

# In-memory revoked token JTIs (for single-node academic deployment)
REVOKED_JTIS: set[str] = set()

# Sliding-window login attempt tracker keyed by (ip, email)
_LOGIN_ATTEMPTS: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def _is_rate_limited(ip: str, email: str) -> bool:
    if current_app.config.get("TESTING"):
        return False
    max_attempts = current_app.config.get("LOGIN_RATE_LIMIT_MAX", 10)
    window = current_app.config.get("LOGIN_RATE_LIMIT_WINDOW", 300)
    now = time.time()
    key = (ip, email)
    bucket = _LOGIN_ATTEMPTS[key]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    return len(bucket) >= max_attempts


def _record_failed_attempt(ip: str, email: str) -> None:
    if current_app.config.get("TESTING"):
        return
    _LOGIN_ATTEMPTS[(ip, email)].append(time.time())


def _clear_attempts(ip: str, email: str) -> None:
    _LOGIN_ATTEMPTS.pop((ip, email), None)


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")
    ip = request.remote_addr or "unknown"

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    if _is_rate_limited(ip, email):
        return (
            jsonify(
                {
                    "error": "Too many failed login attempts. Please wait a few minutes and try again."
                }
            ),
            429,
        )

    user = User.query.filter_by(email=email).first()
    if user is None or not user.check_password(password):
        _record_failed_attempt(ip, email)
        log_audit(
            user=None,
            action="LOGIN_FAILED",
            entity_type="auth",
            entity_id=email,
            description=f"Failed login attempt for email '{email}' from {ip}.",
        )
        db.session.commit()
        return jsonify({"error": "Invalid email or password."}), 401

    if not user.is_active:
        return jsonify({"error": "Your account is inactive. Contact an administrator."}), 403

    _clear_attempts(ip, email)
    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "email": user.email, "name": user.name},
    )

    log_audit(
        user=user,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        description=f"User '{user.email}' ({user.role}) logged in successfully.",
    )
    db.session.commit()

    allow_finance_supplier = SystemSetting.get_bool(
        "allow_finance_supplier_create",
        default=current_app.config.get("ALLOW_FINANCE_SUPPLIER_CREATE", True),
    )

    return (
        jsonify(
            {
                "message": "Login successful.",
                "access_token": token,
                "user": user.to_dict(),
                "permissions": {
                    "can_finance_create_supplier": allow_finance_supplier,
                },
            }
        ),
        200,
    )


@auth_bp.route("/me", methods=["GET"])
@jwt_required_active
def me():
    user = get_current_user()
    allow_finance_supplier = SystemSetting.get_bool(
        "allow_finance_supplier_create",
        default=current_app.config.get("ALLOW_FINANCE_SUPPLIER_CREATE", True),
    )
    return (
        jsonify(
            {
                "user": user.to_dict(),
                "permissions": {
                    "can_finance_create_supplier": allow_finance_supplier,
                },
            }
        ),
        200,
    )


@auth_bp.route("/logout", methods=["POST"])
@jwt_required_active
def logout():
    user = get_current_user()
    jti = get_jwt().get("jti")
    if jti:
        REVOKED_JTIS.add(jti)

    log_audit(
        user=user,
        action="USER_LOGOUT",
        entity_type="user",
        entity_id=user.id,
        description=f"User '{user.email}' logged out.",
    )
    db.session.commit()
    return jsonify({"message": "Logged out successfully."}), 200
