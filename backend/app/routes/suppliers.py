"""Supplier management routes."""

from flask import Blueprint, current_app, jsonify, request

from ..models import Supplier, SystemSetting, db
from ..utils.decorators import get_current_user, jwt_required_active, log_audit, roles_required
from ..utils.validators import validate_supplier_payload

suppliers_bp = Blueprint("suppliers", __name__)


def _generate_supplier_code() -> str:
    last = Supplier.query.order_by(Supplier.id.desc()).first()
    next_num = (last.id + 1) if last else 1
    code = f"SUP-{next_num:04d}"
    while Supplier.query.filter_by(supplier_code=code).first() is not None:
        next_num += 1
        code = f"SUP-{next_num:04d}"
    return code


def _can_create_supplier(user) -> bool:
    if user.role == "admin":
        return True
    if user.role == "finance":
        return SystemSetting.get_bool(
            "allow_finance_supplier_create",
            default=current_app.config.get("ALLOW_FINANCE_SUPPLIER_CREATE", True),
        )
    return False


@suppliers_bp.route("", methods=["GET"])
@jwt_required_active
def list_suppliers():
    search = str(request.args.get("search") or "").strip()
    status = str(request.args.get("status") or "").strip().lower()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))

    query = Supplier.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            db.or_(
                Supplier.supplier_name.ilike(like_term),
                Supplier.company_name.ilike(like_term),
                Supplier.supplier_code.ilike(like_term),
                Supplier.email.ilike(like_term),
                Supplier.gstin.ilike(like_term),
            )
        )
    if status == "active":
        query = query.filter(Supplier.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(Supplier.is_active.is_(False))

    pagination = query.order_by(Supplier.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return (
        jsonify(
            {
                "suppliers": [s.to_dict(include_stats=True) for s in pagination.items],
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


@suppliers_bp.route("", methods=["POST"])
@jwt_required_active
def create_supplier():
    user = get_current_user()
    if not _can_create_supplier(user):
        return (
            jsonify(
                {
                    "error": "Forbidden: supplier registration is restricted to administrators."
                }
            ),
            403,
        )

    data = request.get_json(silent=True) or {}
    is_valid, errors = validate_supplier_payload(data, partial=False)
    if not is_valid:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    code = str(data.get("supplier_code") or "").strip().upper() or _generate_supplier_code()
    if Supplier.query.filter_by(supplier_code=code).first() is not None:
        return jsonify({"error": f"Supplier code '{code}' already exists."}), 409

    gstin = str(data.get("gstin") or "").strip().upper() or None
    supplier = Supplier(
        supplier_code=code,
        supplier_name=str(data.get("supplier_name")).strip(),
        company_name=str(data.get("company_name") or data.get("supplier_name")).strip(),
        email=str(data.get("email")).strip().lower(),
        phone=str(data.get("phone")).strip(),
        address=str(data.get("address")).strip(),
        gstin=gstin,
        is_active=True,
    )
    db.session.add(supplier)
    db.session.flush()

    log_audit(
        user=user,
        action="SUPPLIER_CREATED",
        entity_type="supplier",
        entity_id=supplier.id,
        description=f"Registered supplier '{supplier.supplier_name}' ({supplier.supplier_code}).",
    )
    db.session.commit()

    return (
        jsonify(
            {
                "message": "Supplier registered successfully.",
                "supplier": supplier.to_dict(include_stats=True),
            }
        ),
        201,
    )


@suppliers_bp.route("/<int:supplier_id>", methods=["GET"])
@jwt_required_active
def get_supplier(supplier_id: int):
    supplier = db.session.get(Supplier, supplier_id)
    if supplier is None:
        return jsonify({"error": "Supplier not found."}), 404

    data = supplier.to_dict(include_stats=True)
    data["invoices"] = [
        inv.to_dict() for inv in supplier.invoices.order_by(db.text("invoice_date DESC")).limit(50).all()
    ]
    return jsonify({"supplier": data}), 200


@suppliers_bp.route("/<int:supplier_id>", methods=["PUT"])
@roles_required("admin")
def update_supplier(supplier_id: int):
    user = get_current_user()
    supplier = db.session.get(Supplier, supplier_id)
    if supplier is None:
        return jsonify({"error": "Supplier not found."}), 404

    data = request.get_json(silent=True) or {}
    is_valid, errors = validate_supplier_payload(data, partial=True)
    if not is_valid:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    if "supplier_name" in data:
        supplier.supplier_name = str(data["supplier_name"]).strip()
    if "company_name" in data:
        supplier.company_name = str(data["company_name"] or supplier.supplier_name).strip()
    if "email" in data:
        supplier.email = str(data["email"]).strip().lower()
    if "phone" in data:
        supplier.phone = str(data["phone"]).strip()
    if "address" in data:
        supplier.address = str(data["address"]).strip()
    if "gstin" in data:
        supplier.gstin = str(data["gstin"] or "").strip().upper() or None

    log_audit(
        user=user,
        action="SUPPLIER_UPDATED",
        entity_type="supplier",
        entity_id=supplier.id,
        description=f"Updated supplier '{supplier.supplier_name}' ({supplier.supplier_code}).",
    )
    db.session.commit()

    return (
        jsonify(
            {
                "message": "Supplier updated successfully.",
                "supplier": supplier.to_dict(include_stats=True),
            }
        ),
        200,
    )


@suppliers_bp.route("/<int:supplier_id>/status", methods=["PATCH"])
@roles_required("admin")
def toggle_supplier_status(supplier_id: int):
    user = get_current_user()
    supplier = db.session.get(Supplier, supplier_id)
    if supplier is None:
        return jsonify({"error": "Supplier not found."}), 404

    data = request.get_json(silent=True) or {}
    if "is_active" in data:
        new_status = bool(data["is_active"])
    else:
        new_status = not supplier.is_active

    supplier.is_active = new_status
    action = "SUPPLIER_ACTIVATED" if new_status else "SUPPLIER_DEACTIVATED"
    label = "activated" if new_status else "deactivated"

    log_audit(
        user=user,
        action=action,
        entity_type="supplier",
        entity_id=supplier.id,
        description=f"Supplier '{supplier.supplier_name}' ({supplier.supplier_code}) {label}.",
    )
    db.session.commit()

    return (
        jsonify(
            {
                "message": f"Supplier {label} successfully.",
                "supplier": supplier.to_dict(include_stats=True),
            }
        ),
        200,
    )
