"""Read-only audit log routes restricted to administrators."""

from flask import Blueprint, jsonify, request

from ..models import AuditLog, db
from ..utils.decorators import roles_required
from ..utils.validators import parse_date

audit_logs_bp = Blueprint("audit_logs", __name__)


@audit_logs_bp.route("", methods=["GET"])
@roles_required("admin")
def list_audit_logs():
    action = str(request.args.get("action") or "").strip()
    entity_type = str(request.args.get("entity_type") or "").strip()
    search = str(request.args.get("search") or "").strip()
    start_date = parse_date(request.args.get("start_date"))
    end_date = parse_date(request.args.get("end_date"))
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 25, type=int)))

    query = AuditLog.query
    if action:
        query = query.filter(AuditLog.action == action)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            db.or_(
                AuditLog.description.ilike(like_term),
                AuditLog.user_name.ilike(like_term),
                AuditLog.action.ilike(like_term),
            )
        )
    if start_date:
        query = query.filter(db.func.date(AuditLog.created_at) >= start_date.isoformat())
    if end_date:
        query = query.filter(db.func.date(AuditLog.created_at) <= end_date.isoformat())

    pagination = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    actions = [
        row[0]
        for row in db.session.query(AuditLog.action).distinct().order_by(AuditLog.action).all()
    ]

    return (
        jsonify(
            {
                "audit_logs": [entry.to_dict() for entry in pagination.items],
                "available_actions": actions,
                "pagination": {
                    "page": pagination.page,
                    "per_page": pagination.per_page,
                    "total": pagination.total,
                    "pages": pagination.pages,
                },
            }
        ),
        200,
    )
