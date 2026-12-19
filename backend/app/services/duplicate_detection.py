"""Transaction-safe duplicate invoice detection and attempt logging."""

from decimal import Decimal

from ..models import DuplicateAttempt, Invoice, User, db
from ..utils.decorators import log_audit
from ..utils.validators import normalize_invoice_number, round_money


def find_duplicate_invoice(
    supplier_id: int,
    invoice_number: str,
    exclude_invoice_id: int | None = None,
) -> Invoice | None:
    """Find an existing invoice with the same supplier and normalized invoice number."""
    normalized = normalize_invoice_number(invoice_number)
    if not normalized or not supplier_id:
        return None
    query = Invoice.query.filter_by(
        supplier_id=supplier_id,
        normalized_invoice_number=normalized,
    )
    if exclude_invoice_id is not None:
        query = query.filter(Invoice.id != exclude_invoice_id)
    return query.first()


def record_duplicate_attempt(
    supplier_id: int,
    submitted_invoice_number: str,
    existing_invoice: Invoice | None,
    submitted_amount: Decimal | None,
    user: User,
) -> DuplicateAttempt:
    """Persist a duplicate invoice submission attempt and write an audit log."""
    normalized = normalize_invoice_number(submitted_invoice_number)
    amount_val = round_money(submitted_amount) if submitted_amount is not None else None

    attempt = DuplicateAttempt(
        supplier_id=supplier_id,
        submitted_invoice_number=submitted_invoice_number.strip(),
        normalized_invoice_number=normalized,
        existing_invoice_id=existing_invoice.id if existing_invoice else None,
        submitted_amount=amount_val,
        attempted_by=user.id,
    )
    db.session.add(attempt)
    db.session.flush()

    existing_ref = (
        f"{existing_invoice.invoice_number} (ID #{existing_invoice.id}, Status: {existing_invoice.status})"
        if existing_invoice
        else "existing record"
    )
    log_audit(
        user=user,
        action="DUPLICATE_INVOICE_ATTEMPT",
        entity_type="duplicate_attempt",
        entity_id=attempt.id,
        description=(
            f"Duplicate Invoice Detected: '{submitted_invoice_number.strip()}' for "
            f"supplier ID {supplier_id} matches {existing_ref}."
        ),
    )
    db.session.commit()
    return attempt


def build_duplicate_error_payload(
    existing_invoice: Invoice | None,
    attempt: DuplicateAttempt,
) -> dict:
    """Build a consistent 409 Conflict JSON payload for duplicate detections."""
    return {
        "error": "Duplicate Invoice Detected",
        "message": (
            f"An invoice with number '{existing_invoice.invoice_number}' already exists "
            f"for this supplier."
            if existing_invoice
            else "A duplicate invoice already exists for this supplier."
        ),
        "duplicate": True,
        "duplicate_attempt_id": attempt.id,
        "existing_invoice": (
            {
                "id": existing_invoice.id,
                "invoice_number": existing_invoice.invoice_number,
                "status": existing_invoice.status,
                "grand_total": float(existing_invoice.grand_total),
                "invoice_date": (
                    existing_invoice.invoice_date.isoformat()
                    if existing_invoice.invoice_date
                    else None
                ),
            }
            if existing_invoice
            else None
        ),
    }
