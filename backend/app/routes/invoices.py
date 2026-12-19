"""Invoice CRUD, submission, attachment upload/download, and duplicate list routes."""

import json

from flask import Blueprint, jsonify, request, send_from_directory

from ..models import DuplicateAttempt, Invoice, Supplier, db
from ..services.invoice_service import create_invoice, update_invoice
from ..services.verification_service import run_invoice_verification
from ..utils.decorators import get_current_user, jwt_required_active, log_audit, roles_required
from ..utils.file_handler import (
    delete_stored_attachment,
    resolve_attachment_path,
    save_invoice_attachment,
)
from ..utils.validators import parse_date

invoices_bp = Blueprint("invoices", __name__)


def _parse_invoice_request() -> tuple[dict, bool, str | None, str | None, str | None]:
    """Support both JSON and multipart/form-data invoice submissions."""
    if request.content_type and "multipart/form-data" in request.content_type:
        form = request.form
        raw_items = form.get("items", "[]")
        try:
            items = json.loads(raw_items)
        except json.JSONDecodeError:
            return {}, False, None, None, "Invalid line items JSON payload."

        data = {
            "invoice_number": form.get("invoice_number"),
            "supplier_id": form.get("supplier_id"),
            "invoice_date": form.get("invoice_date"),
            "due_date": form.get("due_date"),
            "currency": form.get("currency", "INR"),
            "description": form.get("description", ""),
            "items": items,
            "submitted_subtotal": form.get("submitted_subtotal") or None,
            "submitted_tax_amount": form.get("submitted_tax_amount") or None,
            "submitted_grand_total": form.get("submitted_grand_total") or None,
        }
        auto_submit = str(form.get("auto_submit", "false")).strip().lower() in {"1", "true", "yes"}

        attachment = request.files.get("attachment")
        stored_name = None
        original_name = None
        if attachment and attachment.filename:
            stored_name, original_name, err = save_invoice_attachment(attachment)
            if err:
                return {}, False, None, None, err
        return data, auto_submit, stored_name, original_name, None

    data = request.get_json(silent=True) or {}
    auto_submit = bool(data.get("auto_submit", False))
    return data, auto_submit, None, None, None


@invoices_bp.route("", methods=["GET"])
@jwt_required_active
def list_invoices():
    user = get_current_user()
    search = str(request.args.get("search") or "").strip()
    status = str(request.args.get("status") or "").strip()
    supplier_id = request.args.get("supplier_id", type=int)
    start_date = parse_date(request.args.get("start_date"))
    end_date = parse_date(request.args.get("end_date"))
    mine = str(request.args.get("mine") or "").strip().lower() in {"1", "true", "yes"}
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 15, type=int)))

    query = Invoice.query.join(Supplier, Invoice.supplier_id == Supplier.id)

    # Finance employees see their own invoices by default unless viewing shared?
    # Admin and approvers see all invoices; finance sees their own submitted invoices.
    if user.role == "finance" or mine:
        query = query.filter(Invoice.created_by == user.id)

    if search:
        like_term = f"%{search}%"
        query = query.filter(
            db.or_(
                Invoice.invoice_number.ilike(like_term),
                Supplier.supplier_name.ilike(like_term),
                Invoice.description.ilike(like_term),
            )
        )
    if status and status in Invoice.VALID_STATUSES:
        query = query.filter(Invoice.status == status)
    if supplier_id:
        query = query.filter(Invoice.supplier_id == supplier_id)
    if start_date:
        query = query.filter(Invoice.invoice_date >= start_date)
    if end_date:
        query = query.filter(Invoice.invoice_date <= end_date)

    pagination = query.order_by(Invoice.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return (
        jsonify(
            {
                "invoices": [inv.to_dict() for inv in pagination.items],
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


@invoices_bp.route("", methods=["POST"])
@roles_required("admin", "finance")
def create_invoice_route():
    user = get_current_user()
    data, auto_submit, stored_name, original_name, parse_err = _parse_invoice_request()
    if parse_err:
        return jsonify({"error": parse_err}), 400

    success, err, status_code = create_invoice(
        data=data,
        user=user,
        attachment_stored=stored_name,
        attachment_original=original_name,
        auto_submit=auto_submit,
    )
    if err:
        if stored_name:
            delete_stored_attachment(stored_name)
        return jsonify(err), status_code
    return jsonify(success), status_code


@invoices_bp.route("/duplicates", methods=["GET"])
@jwt_required_active
def list_duplicate_attempts():
    user = get_current_user()
    query = DuplicateAttempt.query
    if user.role == "finance":
        query = query.filter(DuplicateAttempt.attempted_by == user.id)
    attempts = query.order_by(DuplicateAttempt.attempted_at.desc()).limit(100).all()
    return jsonify({"duplicates": [a.to_dict() for a in attempts], "total": len(attempts)}), 200


@invoices_bp.route("/<int:invoice_id>", methods=["GET"])
@jwt_required_active
def get_invoice(invoice_id: int):
    user = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404
    if user.role == "finance" and invoice.created_by != user.id:
        return jsonify({"error": "Forbidden: you can only view your own invoices."}), 403
    return jsonify({"invoice": invoice.to_dict(include_details=True)}), 200


@invoices_bp.route("/<int:invoice_id>", methods=["PUT"])
@roles_required("admin", "finance")
def update_invoice_route(invoice_id: int):
    user = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404
    if user.role == "finance" and invoice.created_by != user.id:
        return jsonify({"error": "Forbidden: you can only edit your own invoices."}), 403

    data = request.get_json(silent=True) or {}
    success, err, status_code = update_invoice(invoice, data, user)
    if err:
        return jsonify(err), status_code
    return jsonify(success), status_code


@invoices_bp.route("/<int:invoice_id>/submit", methods=["POST"])
@roles_required("admin", "finance")
def submit_invoice(invoice_id: int):
    user = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404
    if user.role == "finance" and invoice.created_by != user.id:
        return jsonify({"error": "Forbidden: you can only submit your own invoices."}), 403

    if invoice.status not in {"Draft", "Needs Review"}:
        return (
            jsonify(
                {
                    "error": f"Invoice in '{invoice.status}' status cannot be submitted for verification."
                }
            ),
            400,
        )

    invoice.status = "Submitted"
    log_audit(
        user=user,
        action="INVOICE_SUBMITTED",
        entity_type="invoice",
        entity_id=invoice.id,
        description=f"Invoice '{invoice.invoice_number}' submitted for automatic verification.",
    )
    db.session.commit()

    verification = run_invoice_verification(invoice, actor=user, update_status=True)
    return (
        jsonify(
            {
                "message": f"Invoice submitted and verified ({verification['invoice_status']}).",
                "invoice": invoice.to_dict(include_details=True),
                "verification": verification,
            }
        ),
        200,
    )


@invoices_bp.route("/<int:invoice_id>/attachment", methods=["POST"])
@roles_required("admin", "finance")
def upload_attachment(invoice_id: int):
    user = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404
    if user.role == "finance" and invoice.created_by != user.id:
        return jsonify({"error": "Forbidden."}), 403

    file_storage = request.files.get("attachment")
    stored_name, original_name, err = save_invoice_attachment(file_storage)
    if err:
        return jsonify({"error": err}), 400

    old_file = invoice.attachment_path
    invoice.attachment_path = stored_name
    invoice.attachment_original_name = original_name

    log_audit(
        user=user,
        action="ATTACHMENT_UPLOADED",
        entity_type="invoice",
        entity_id=invoice.id,
        description=f"Uploaded attachment '{original_name}' for invoice '{invoice.invoice_number}'.",
    )
    db.session.commit()
    if old_file:
        delete_stored_attachment(old_file)

    return (
        jsonify(
            {
                "message": "Attachment uploaded successfully.",
                "attachment_original_name": original_name,
            }
        ),
        200,
    )


@invoices_bp.route("/<int:invoice_id>/attachment", methods=["GET"])
@jwt_required_active
def download_attachment(invoice_id: int):
    user = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404
    if user.role == "finance" and invoice.created_by != user.id:
        return jsonify({"error": "Forbidden."}), 403
    if not invoice.attachment_path:
        return jsonify({"error": "No attachment found for this invoice."}), 404

    directory, filename = resolve_attachment_path(invoice.attachment_path)
    if directory is None or filename is None:
        return jsonify({"error": "Attachment file is unavailable."}), 404

    response = send_from_directory(
        directory,
        filename,
        as_attachment=True,
        download_name=invoice.attachment_original_name or filename,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
