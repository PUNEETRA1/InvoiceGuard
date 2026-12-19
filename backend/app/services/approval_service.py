"""Approval, rejection, manual override, and mark-paid workflow service."""

from ..models import Approval, Invoice, User, VerificationResult, db
from ..utils.decorators import log_audit


def approve_invoice(
    invoice: Invoice,
    approver: User,
    comments: str = "",
    override: bool = False,
) -> tuple[dict | None, dict | None, int]:
    """Approve an invoice enforcing segregation of duties and verification gates."""
    if invoice.created_by == approver.id:
        return (
            None,
            {
                "error": "Conflict of interest: you cannot approve an invoice that you submitted."
            },
            403,
        )

    previous_status = invoice.status
    comments = (comments or "").strip()

    if invoice.status == "Pending Approval":
        is_override = False
        decision_label = "Approved"
        audit_action = "INVOICE_APPROVED"
    elif invoice.status == "Needs Review":
        if not override:
            return (
                None,
                {
                    "error": (
                        "This invoice requires manual review due to failed verification checks. "
                        "Provide override=true and a documented reason to override."
                    )
                },
                400,
            )
        # Never silently bypass duplicate detection failures
        dup_fail = VerificationResult.query.filter_by(
            invoice_id=invoice.id,
            check_type="duplicate_detection",
            result_status="Failed",
        ).first()
        if dup_fail is not None:
            return (
                None,
                {
                    "error": "Duplicate invoice failures cannot be overridden for approval."
                },
                400,
            )
        if not comments:
            return (
                None,
                {
                    "error": "A documented reason is required for manual verification override."
                },
                400,
            )
        is_override = True
        decision_label = "Override Approved"
        audit_action = "MANUAL_OVERRIDE_APPROVAL"
    else:
        return (
            None,
            {
                "error": (
                    f"Cannot approve an invoice in '{invoice.status}' status. "
                    "Only 'Pending Approval' (or 'Needs Review' with explicit override) invoices can be approved."
                )
            },
            400,
        )

    invoice.status = "Approved"
    approval = Approval(
        invoice_id=invoice.id,
        approver_id=approver.id,
        decision=decision_label,
        comments=comments,
        is_override=is_override,
        previous_status=previous_status,
    )
    db.session.add(approval)
    db.session.flush()

    desc = (
        f"Invoice '{invoice.invoice_number}' {decision_label.lower()} "
        f"(previous status: '{previous_status}', new status: 'Approved')."
    )
    if comments:
        desc += f" Reason/Notes: {comments}"

    log_audit(
        user=approver,
        action=audit_action,
        entity_type="invoice",
        entity_id=invoice.id,
        description=desc,
    )
    db.session.commit()

    return (
        {
            "message": f"Invoice {decision_label.lower()} successfully.",
            "invoice": invoice.to_dict(include_details=True),
            "approval": approval.to_dict(),
        },
        None,
        200,
    )


def reject_invoice(
    invoice: Invoice,
    approver: User,
    comments: str,
) -> tuple[dict | None, dict | None, int]:
    """Reject a Pending Approval or Needs Review invoice with a mandatory reason."""
    if invoice.created_by == approver.id:
        return (
            None,
            {
                "error": "Conflict of interest: you cannot reject an invoice that you submitted."
            },
            403,
        )

    if invoice.status not in {"Pending Approval", "Needs Review"}:
        return (
            None,
            {
                "error": f"Cannot reject an invoice in '{invoice.status}' status."
            },
            400,
        )

    reason = (comments or "").strip()
    if not reason:
        return (
            None,
            {"error": "A rejection reason is required."},
            400,
        )

    previous_status = invoice.status
    invoice.status = "Rejected"

    approval = Approval(
        invoice_id=invoice.id,
        approver_id=approver.id,
        decision="Rejected",
        comments=reason,
        is_override=False,
        previous_status=previous_status,
    )
    db.session.add(approval)
    db.session.flush()

    log_audit(
        user=approver,
        action="INVOICE_REJECTED",
        entity_type="invoice",
        entity_id=invoice.id,
        description=(
            f"Invoice '{invoice.invoice_number}' rejected "
            f"(previous status: '{previous_status}'). Reason: {reason}"
        ),
    )
    db.session.commit()

    return (
        {
            "message": "Invoice rejected.",
            "invoice": invoice.to_dict(include_details=True),
            "approval": approval.to_dict(),
        },
        None,
        200,
    )


def mark_invoice_paid(
    invoice: Invoice,
    actor: User,
    reference_note: str = "",
) -> tuple[dict | None, dict | None, int]:
    """Mark an Approved invoice as Paid (academic demonstration only; no bank integration)."""
    if invoice.status != "Approved":
        return (
            None,
            {
                "error": "Only Approved invoices can be marked as Paid."
            },
            400,
        )

    note = (reference_note or "Marked as paid (demo record – no bank transaction processed).").strip()
    previous_status = invoice.status
    invoice.status = "Paid"

    approval = Approval(
        invoice_id=invoice.id,
        approver_id=actor.id,
        decision="Marked Paid",
        comments=note,
        is_override=False,
        previous_status=previous_status,
    )
    db.session.add(approval)
    db.session.flush()

    log_audit(
        user=actor,
        action="INVOICE_MARKED_PAID",
        entity_type="invoice",
        entity_id=invoice.id,
        description=f"Invoice '{invoice.invoice_number}' marked as Paid. Note: {note}",
    )
    db.session.commit()

    return (
        {
            "message": "Invoice marked as Paid (demonstration record only).",
            "invoice": invoice.to_dict(include_details=True),
            "approval": approval.to_dict(),
        },
        None,
        200,
    )
