"""Reporting, analytics, and CSV export routes."""

from flask import Blueprint, Response, jsonify, request

from ..services.report_service import (
    generate_invoices_csv,
    get_dashboard_summary,
    get_filtered_invoices_report,
    get_monthly_trends,
    get_supplier_breakdown,
)
from ..utils.decorators import get_current_user, jwt_required_active

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/dashboard", methods=["GET"])
@jwt_required_active
def dashboard():
    user = get_current_user()
    user_scope = user.id if user.role == "finance" else None
    summary = get_dashboard_summary(
        user_id=user_scope,
        start_date_str=request.args.get("start_date"),
        end_date_str=request.args.get("end_date"),
    )
    summary["supplier_breakdown"] = get_supplier_breakdown(
        start_date_str=request.args.get("start_date"),
        end_date_str=request.args.get("end_date"),
    ) if user.role != "finance" else []
    return jsonify(summary), 200


@reports_bp.route("/invoices", methods=["GET"])
@jwt_required_active
def invoices_report():
    user = get_current_user()
    status = str(request.args.get("status") or "").strip() or None
    supplier_id = request.args.get("supplier_id", type=int)
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    export_format = str(request.args.get("format") or "json").strip().lower()

    invoices = get_filtered_invoices_report(
        status=status,
        supplier_id=supplier_id,
        start_date_str=start_date,
        end_date_str=end_date,
    )
    if user.role == "finance":
        invoices = [inv for inv in invoices if inv.created_by == user.id]

    if export_format == "csv":
        csv_data = generate_invoices_csv(invoices)
        return Response(
            csv_data,
            mimetype="text/csv",
            headers={
                "Content-Disposition": "attachment; filename=invoiceguard_report.csv",
                "X-Content-Type-Options": "nosniff",
            },
        )

    supplier_totals = get_supplier_breakdown(start_date, end_date)
    return (
        jsonify(
            {
                "invoices": [inv.to_dict() for inv in invoices],
                "total": len(invoices),
                "total_value": round(sum(float(i.grand_total or 0) for i in invoices), 2),
                "supplier_breakdown": supplier_totals if user.role != "finance" else [],
            }
        ),
        200,
    )


@reports_bp.route("/monthly", methods=["GET"])
@jwt_required_active
def monthly_report():
    user = get_current_user()
    user_scope = user.id if user.role == "finance" else None
    trends = get_monthly_trends(
        start_date_str=request.args.get("start_date"),
        end_date_str=request.args.get("end_date"),
        user_id=user_scope,
    )
    return jsonify({"monthly_trends": trends}), 200
