"""Admin user management and system settings routes."""

from flask import Blueprint, current_app, jsonify, request

from ..models import SystemSetting, User, db
from ..utils.decorators import get_current_user, log_audit, roles_required
from ..utils.validators import validate_email

users_bp = Blueprint("users", __name__)


@users_bp.route("", methods=["GET"])
@roles_required("admin")
def list_users():
    search = str(request.args.get("search") or "").strip().lower()
    role = str(request.args.get("role") or "").strip().lower()
    status = str(request.args.get("status") or "").strip().lower()

    query = User.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            db.or_(User.name.ilike(like_term), User.email.ilike(like_term))
        )
    if role in User.VALID_ROLES:
        query = query.filter(User.role == role)
    if status == "active":
        query = query.filter(User.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(User.is_active.is_(False))

    users = query.order_by(User.created_at.desc()).all()
    allow_finance_supplier = SystemSetting.get_bool(
        "allow_finance_supplier_create",
        default=current_app.config.get("ALLOW_FINANCE_SUPPLIER_CREATE", True),
    )
    return (
        jsonify(
            {
                "users": [u.to_dict() for u in users],
                "total": len(users),
                "settings": {
                    "allow_finance_supplier_create": allow_finance_supplier,
                },
            }
        ),
        200,
    )


@users_bp.route("", methods=["POST"])
@roles_required("admin")
def create_user():
    admin = get_current_user()
    data = request.get_json(silent=True) or {}

    name = str(data.get("name") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = str(data.get("password") or "")
    role = str(data.get("role") or "finance").strip().lower()

    errors: list[str] = []
    if not name:
        errors.append("Name is required.")
    if not validate_email(email):
        errors.append("A valid email address is required.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters long.")
    if role not in User.VALID_ROLES:
        errors.append(f"Role must be one of: {', '.join(User.VALID_ROLES)}.")

    if errors:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    if User.query.filter_by(email=email).first() is not None:
        return jsonify({"error": "A user with this email already exists."}), 409

    user = User(name=name, email=email, role=role, is_active=bool(data.get("is_active", True)))
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    log_audit(
        user=admin,
        action="USER_CREATED",
        entity_type="user",
        entity_id=user.id,
        description=f"Created user '{user.email}' with role '{user.role}'.",
    )
    db.session.commit()
    return jsonify({"message": "User created successfully.", "user": user.to_dict()}), 201


@users_bp.route("/<int:user_id>", methods=["PUT"])
@roles_required("admin")
def update_user(user_id: int):
    admin = get_current_user()
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "User not found."}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data:
        name = str(data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "Name cannot be empty."}), 400
        user.name = name

    if "role" in data:
        role = str(data.get("role") or "").strip().lower()
        if role not in User.VALID_ROLES:
            return jsonify({"error": f"Invalid role. Allowed: {', '.join(User.VALID_ROLES)}."}), 400
        if user.id == admin.id and role != "admin":
            return jsonify({"error": "You cannot remove your own admin role."}), 400
        user.role = role

    if "is_active" in data:
        is_active = bool(data.get("is_active"))
        if user.id == admin.id and not is_active:
            return jsonify({"error": "You cannot deactivate your own account."}), 400
        user.is_active = is_active

    if data.get("password"):
        new_password = str(data.get("password"))
        if len(new_password) < 6:
            return jsonify({"error": "Password must be at least 6 characters long."}), 400
        user.set_password(new_password)

    log_audit(
        user=admin,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=user.id,
        description=f"Updated user '{user.email}' (role={user.role}, active={user.is_active}).",
    )
    db.session.commit()
    return jsonify({"message": "User updated successfully.", "user": user.to_dict()}), 200


@users_bp.route("/settings", methods=["PUT"])
@roles_required("admin")
def update_settings():
    admin = get_current_user()
    data = request.get_json(silent=True) or {}
    if "allow_finance_supplier_create" in data:
        val = bool(data["allow_finance_supplier_create"])
        SystemSetting.set_value("allow_finance_supplier_create", "true" if val else "false")
        log_audit(
            user=admin,
            action="SETTING_UPDATED",
            entity_type="setting",
            entity_id="allow_finance_supplier_create",
            description=f"Set finance supplier registration permission to {val}.",
        )
        db.session.commit()

    return (
        jsonify(
            {
                "message": "Settings updated.",
                "settings": {
                    "allow_finance_supplier_create": SystemSetting.get_bool(
                        "allow_finance_supplier_create",
                        default=current_app.config.get("ALLOW_FINANCE_SUPPLIER_CREATE", True),
                    )
                },
            }
        ),
        200,
    )
