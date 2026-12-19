"""Approval workflow routes."""

from flask import Blueprint, jsonify, request

from ..models import Approval, Invoice, db
from ..services.approval_service import approve_invoice, mark_invoice_paid, reject_invoice
from ..utils.decorators import get_current_user, jwt_required_active, roles_required

approvals_bp = Blueprint("approvals", __name__)


@approvals_bp.route("/approvals/pending", methods=["GET"])
@roles_required("admin", "approver")
def list_pending_approvals():
    include_review = str(request.args.get("include_review", "true")).strip().lower() in {
        "1",
        "true",
        "yes",
    }
    statuses = ["Pending Approval", "Needs Review"] if include_review else ["Pending Approval"]
    invoices = (
        Invoice.query.filter(Invoice.status.in_(statuses))
        .order_by(Invoice.created_at.desc())
        .all()
    )
    return (
        jsonify(
            {
                "invoices": [inv.to_dict(include_details=True) for inv in invoices],
                "total": len(invoices),
            }
        ),
        200,
    )


@approvals_bp.route("/approvals/history", methods=["GET"])
@jwt_required_active
def list_approval_history():
    approvals = Approval.query.order_by(Approval.created_at.desc()).limit(100).all()
    return jsonify({"history": [a.to_dict() for a in approvals], "total": len(approvals)}), 200


@approvals_bp.route("/invoices/<int:invoice_id>/approve", methods=["POST"])
@roles_required("admin", "approver")
def approve_invoice_route(invoice_id: int):
    approver = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404

    data = request.get_json(silent=True) or {}
    comments = data.get("comments") or data.get("reason") or ""
    override = bool(data.get("override", False))

    success, err, status_code = approve_invoice(
        invoice=invoice,
        approver=approver,
        comments=comments,
        override=override,
    )
    if err:
        return jsonify(err), status_code
    return jsonify(success), status_code


@approvals_bp.route("/invoices/<int:invoice_id>/reject", methods=["POST"])
@roles_required("admin", "approver")
def reject_invoice_route(invoice_id: int):
    approver = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404

    data = request.get_json(silent=True) or {}
    reason = data.get("reason") or data.get("comments") or ""

    success, err, status_code = reject_invoice(
        invoice=invoice,
        approver=approver,
        comments=reason,
    )
    if err:
        return jsonify(err), status_code
    return jsonify(success), status_code


@approvals_bp.route("/invoices/<int:invoice_id>/mark-paid", methods=["POST"])
@roles_required("admin")
def mark_paid_route(invoice_id: int):
    actor = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404

    data = request.get_json(silent=True) or {}
    note = data.get("reference") or data.get("comments") or ""

    success, err, status_code = mark_invoice_paid(
        invoice=invoice,
        actor=actor,
        reference_note=note,
    )
    if err:
        return jsonify(err), status_code
    return jsonify(success), status_code
