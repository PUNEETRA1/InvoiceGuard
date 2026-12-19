"""Authentication, RBAC, and audit logging helper decorators."""

from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from ..models import AuditLog, User, db


def get_current_user() -> User | None:
    """Retrieve the authenticated active User from the current JWT identity."""
    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None
    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


def jwt_required_active(fn):
    """Ensure request has a valid JWT belonging to an active user."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if user is None:
            return jsonify({"error": "Authentication required or account inactive."}), 401
        return fn(*args, **kwargs)

    return wrapper


def roles_required(*allowed_roles: str):
    """Restrict endpoint access to active users holding one of the specified roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if user is None:
                return jsonify({"error": "Authentication required or account inactive."}), 401
            if user.role not in allowed_roles:
                return (
                    jsonify(
                        {
                            "error": "Forbidden: you do not have permission to perform this action."
                        }
                    ),
                    403,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def log_audit(
    user: User | None,
    action: str,
    entity_type: str,
    entity_id: str | int | None,
    description: str,
) -> AuditLog:
    """Stage an audit log record in the current SQLAlchemy session."""
    entry = AuditLog(
        user_id=user.id if user else None,
        user_name=user.name if user else "System",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        description=description,
    )
    db.session.add(entry)
    return entry
