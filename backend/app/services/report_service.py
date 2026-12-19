"""Reporting and analytics queries backed strictly by live SQLite data."""

import csv
import io
from collections import defaultdict
from datetime import date

from sqlalchemy import func

from ..models import (
    AuditLog,
    DuplicateAttempt,
    Invoice,
    Supplier,
    VerificationResult,
    db,
)
from ..utils.validators import parse_date


def _apply_date_filter(query, column, start_date: date | None, end_date: date | None):
    if start_date:
        query = query.filter(column >= start_date)
    if end_date:
        query = query.filter(column <= end_date)
    return query


def get_dashboard_summary(
    user_id: int | None = None,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
) -> dict:
    """Compute real-time dashboard KPIs, status distribution, and recent records."""
    start_date = parse_date(start_date_str)
    end_date = parse_date(end_date_str)

    inv_query = _apply_date_filter(Invoice.query, Invoice.invoice_date, start_date, end_date)
    if user_id is not None:
        inv_query = inv_query.filter(Invoice.created_by == user_id)

    invoices = inv_query.all()
    invoice_ids = [inv.id for inv in invoices]

    status_counts = defaultdict(int)
    total_value = 0.0
    approved_value = 0.0
    for inv in invoices:
        status_counts[inv.status] += 1
        val = float(inv.grand_total or 0)
        total_value += val
        if inv.status in {"Approved", "Paid"}:
            approved_value += val

    # Duplicate attempts query
    dup_query = DuplicateAttempt.query
    if user_id is not None:
        dup_query = dup_query.filter(DuplicateAttempt.attempted_by == user_id)
    if start_date:
        dup_query = dup_query.filter(func.date(DuplicateAttempt.attempted_at) >= start_date.isoformat())
    if end_date:
        dup_query = dup_query.filter(func.date(DuplicateAttempt.attempted_at) <= end_date.isoformat())
    duplicate_attempts = dup_query.count()

    # Verified invoices & amount mismatch counts
    verified_invoices = 0
    calculation_errors = 0
    if invoice_ids:
        verified_invoices = (
            db.session.query(func.count(func.distinct(VerificationResult.invoice_id)))
            .filter(VerificationResult.invoice_id.in_(invoice_ids))
            .scalar()
            or 0
        )
        calculation_errors = (
            db.session.query(func.count(func.distinct(VerificationResult.invoice_id)))
            .filter(
                VerificationResult.invoice_id.in_(invoice_ids),
                VerificationResult.check_type == "amount_verification",
                VerificationResult.result_status.in_(["Failed", "Requires Manual Review"]),
            )
            .scalar()
            or 0
        )

    active_suppliers = Supplier.query.filter_by(is_active=True).count()
    total_suppliers = Supplier.query.count()

    recent_invoices = (
        inv_query.order_by(Invoice.created_at.desc()).limit(6).all()
    )

    activity_query = AuditLog.query
    if user_id is not None:
        activity_query = activity_query.filter(AuditLog.user_id == user_id)
    recent_activity = activity_query.order_by(AuditLog.created_at.desc()).limit(8).all()

    return {
        "kpis": {
            "total_invoices": len(invoices),
            "verified_invoices": verified_invoices,
            "duplicate_submissions": duplicate_attempts,
            "needs_review": status_counts["Needs Review"],
            "pending_approvals": status_counts["Pending Approval"],
            "approved_invoices": status_counts["Approved"],
            "paid_invoices": status_counts["Paid"],
            "rejected_invoices": status_counts["Rejected"],
            "draft_invoices": status_counts["Draft"],
            "calculation_errors": calculation_errors,
            "total_invoice_value": round(total_value, 2),
            "approved_invoice_value": round(approved_value, 2),
            "active_suppliers": active_suppliers,
            "total_suppliers": total_suppliers,
        },
        "status_breakdown": {
            "Draft": status_counts["Draft"],
            "Submitted": status_counts["Submitted"],
            "Needs Review": status_counts["Needs Review"],
            "Pending Approval": status_counts["Pending Approval"],
            "Approved": status_counts["Approved"],
            "Rejected": status_counts["Rejected"],
            "Paid": status_counts["Paid"],
        },
        "monthly_trends": get_monthly_trends(start_date_str, end_date_str, user_id=user_id),
        "recent_invoices": [inv.to_dict() for inv in recent_invoices],
        "recent_activity": [entry.to_dict() for entry in recent_activity],
    }


def get_monthly_trends(
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    user_id: int | None = None,
) -> list[dict]:
    """Group invoices by YYYY-MM returning counts and total value."""
    start_date = parse_date(start_date_str)
    end_date = parse_date(end_date_str)

    inv_query = _apply_date_filter(Invoice.query, Invoice.invoice_date, start_date, end_date)
    if user_id is not None:
        inv_query = inv_query.filter(Invoice.created_by == user_id)

    buckets: dict[str, dict] = defaultdict(lambda: {"count": 0, "total_value": 0.0, "approved_count": 0})
    for inv in inv_query.order_by(Invoice.invoice_date.asc()).all():
        month_key = inv.invoice_date.strftime("%Y-%m")
        buckets[month_key]["count"] += 1
        buckets[month_key]["total_value"] += float(inv.grand_total or 0)
        if inv.status in {"Approved", "Paid"}:
            buckets[month_key]["approved_count"] += 1

    return [
        {
            "month": month,
            "count": values["count"],
            "approved_count": values["approved_count"],
            "total_value": round(values["total_value"], 2),
        }
        for month, values in sorted(buckets.items())
    ]


def get_supplier_breakdown(
    start_date_str: str | None = None,
    end_date_str: str | None = None,
) -> list[dict]:
    """Aggregate invoice counts and total monetary value per supplier."""
    start_date = parse_date(start_date_str)
    end_date = parse_date(end_date_str)

    inv_query = _apply_date_filter(Invoice.query, Invoice.invoice_date, start_date, end_date)
    agg: dict[int, dict] = {}
    for inv in inv_query.all():
        sid = inv.supplier_id
        if sid not in agg:
            agg[sid] = {
                "supplier_id": sid,
                "supplier_name": inv.supplier.supplier_name if inv.supplier else f"Supplier #{sid}",
                "supplier_code": inv.supplier.supplier_code if inv.supplier else "",
                "invoice_count": 0,
                "total_value": 0.0,
            }
        agg[sid]["invoice_count"] += 1
        agg[sid]["total_value"] += float(inv.grand_total or 0)

    result = list(agg.values())
    for row in result:
        row["total_value"] = round(row["total_value"], 2)
    result.sort(key=lambda r: r["total_value"], reverse=True)
    return result


def get_filtered_invoices_report(
    status: str | None = None,
    supplier_id: int | None = None,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
) -> list[Invoice]:
    query = Invoice.query
    if status:
        query = query.filter(Invoice.status == status)
    if supplier_id:
        query = query.filter(Invoice.supplier_id == supplier_id)
    query = _apply_date_filter(
        query, Invoice.invoice_date, parse_date(start_date_str), parse_date(end_date_str)
    )
    return query.order_by(Invoice.invoice_date.desc(), Invoice.id.desc()).all()


def generate_invoices_csv(invoices: list[Invoice]) -> str:
    """Serialize invoice report rows to CSV safely."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Invoice ID",
            "Invoice Number",
            "Supplier Code",
            "Supplier Name",
            "Invoice Date",
            "Due Date",
            "Currency",
            "Subtotal",
            "Tax Amount",
            "Grand Total",
            "Verification Status",
            "Approval Status",
            "Submitted By",
        ]
    )
    for inv in invoices:
        writer.writerow(
            [
                inv.id,
                inv.invoice_number,
                inv.supplier.supplier_code if inv.supplier else "",
                inv.supplier.supplier_name if inv.supplier else "",
                inv.invoice_date.isoformat() if inv.invoice_date else "",
                inv.due_date.isoformat() if inv.due_date else "",
                inv.currency,
                f"{float(inv.subtotal):.2f}",
                f"{float(inv.tax_amount):.2f}",
                f"{float(inv.grand_total):.2f}",
                inv.verification_summary(),
                inv.status,
                inv.creator.name if inv.creator else "",
            ]
        )
    return output.getvalue()
