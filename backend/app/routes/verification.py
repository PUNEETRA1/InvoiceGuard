"""Invoice verification routes."""

from flask import Blueprint, jsonify

from ..models import Invoice, db
from ..services.verification_service import run_invoice_verification
from ..utils.decorators import get_current_user, jwt_required_active

verification_bp = Blueprint("verification", __name__)


@verification_bp.route("/<int:invoice_id>/verify", methods=["POST"])
@jwt_required_active
def verify_invoice(invoice_id: int):
    user = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404
    if user.role == "finance" and invoice.created_by != user.id:
        return jsonify({"error": "Forbidden."}), 403

    should_update_status = invoice.status in {"Draft", "Submitted", "Needs Review", "Pending Approval"}
    result = run_invoice_verification(invoice, actor=user, update_status=should_update_status)
    return jsonify({"verification": result, "invoice": invoice.to_dict(include_details=True)}), 200


@verification_bp.route("/<int:invoice_id>/verification", methods=["GET"])
@jwt_required_active
def get_verification_results(invoice_id: int):
    user = get_current_user()
    invoice = db.session.get(Invoice, invoice_id)
    if invoice is None:
        return jsonify({"error": "Invoice not found."}), 404
    if user.role == "finance" and invoice.created_by != user.id:
        return jsonify({"error": "Forbidden."}), 403

    return (
        jsonify(
            {
                "invoice_id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "invoice_status": invoice.status,
                "overall_status": invoice.verification_summary(),
                "results": [r.to_dict() for r in invoice.verification_results],
            }
        ),
        200,
    )
