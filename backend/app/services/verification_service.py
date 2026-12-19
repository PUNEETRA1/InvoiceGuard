"""Automatic invoice verification engine using Decimal arithmetic."""

from decimal import Decimal

from flask import current_app

from ..models import Invoice, Supplier, User, VerificationResult, db
from ..utils.decorators import log_audit
from ..utils.validators import (
    STANDARD_GST_RATES,
    round_money,
    to_decimal,
)
from .duplicate_detection import find_duplicate_invoice


def calculate_line_item(quantity: Decimal, unit_price: Decimal, tax_rate: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Calculate (taxable_amount, tax_amount, total_amount) using ROUND_HALF_UP."""
    taxable = round_money(quantity * unit_price)
    tax = round_money(taxable * tax_rate / Decimal("100"))
    total = round_money(taxable + tax)
    return taxable, tax, total


def recalculate_invoice_totals(invoice: Invoice) -> tuple[Decimal, Decimal, Decimal]:
    """Sum rounded line item values using Decimal arithmetic."""
    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    for item in invoice.items:
        qty = to_decimal(item.quantity, Decimal("0"))
        price = to_decimal(item.unit_price, Decimal("0"))
        rate = to_decimal(item.tax_rate, Decimal("0"))
        taxable, tax, _ = calculate_line_item(qty, price, rate)
        subtotal += taxable
        tax_total += tax
    subtotal = round_money(subtotal)
    tax_total = round_money(tax_total)
    grand_total = round_money(subtotal + tax_total)
    return subtotal, tax_total, grand_total


def run_invoice_verification(
    invoice: Invoice,
    actor: User | None = None,
    update_status: bool = True,
) -> dict:
    """Execute all mandatory verification checks and persist VerificationResult rows.

    Checks performed:
      1. Required Fields Validation
      2. Supplier Verification (registered & active in internal database)
      3. Duplicate Invoice Detection (supplier_id + normalized_invoice_number)
      4. Amount Verification (Decimal recalculation vs submitted totals)
      5. GST / Tax Rate Check (standard slab advisory)
    """
    tolerance = to_decimal(current_app.config.get("AMOUNT_TOLERANCE"), Decimal("0.05"))
    results: list[tuple[str, str, str]] = []

    # 1. Required fields & line item integrity
    field_issues: list[str] = []
    if not invoice.invoice_number or not invoice.invoice_number.strip():
        field_issues.append("Invoice number is missing.")
    if not invoice.supplier_id:
        field_issues.append("Supplier is not selected.")
    if not invoice.invoice_date:
        field_issues.append("Invoice date is missing.")
    if not invoice.due_date:
        field_issues.append("Due date is missing.")
    elif invoice.invoice_date and invoice.due_date < invoice.invoice_date:
        field_issues.append("Due date cannot be earlier than the invoice date.")

    if not invoice.items:
        field_issues.append("At least one invoice line item is required.")
    else:
        for idx, item in enumerate(invoice.items, start=1):
            qty = to_decimal(item.quantity, Decimal("0"))
            price = to_decimal(item.unit_price, Decimal("-1"))
            rate = to_decimal(item.tax_rate, Decimal("-1"))
            if not (item.description or "").strip():
                field_issues.append(f"Line item #{idx} is missing a description.")
            if qty <= Decimal("0"):
                field_issues.append(f"Line item #{idx} must have a positive quantity.")
            if price < Decimal("0"):
                field_issues.append(f"Line item #{idx} unit price cannot be negative.")
            if rate < Decimal("0") or rate > Decimal("100"):
                field_issues.append(f"Line item #{idx} tax rate must be between 0% and 100%.")

    if field_issues:
        results.append(
            (
                "required_fields",
                "Failed",
                "Required field validation failed: " + " ".join(field_issues),
            )
        )
    else:
        results.append(
            (
                "required_fields",
                "Passed",
                f"All required fields and {len(invoice.items)} line item(s) are valid.",
            )
        )

    # 2. Supplier verification (internal registry check only)
    supplier = db.session.get(Supplier, invoice.supplier_id) if invoice.supplier_id else None
    if supplier is None:
        results.append(
            (
                "supplier_verification",
                "Failed",
                "Supplier Verification Failed: Selected supplier does not exist in registered records.",
            )
        )
    elif not supplier.is_active:
        results.append(
            (
                "supplier_verification",
                "Failed",
                f"Supplier Verification Failed: Supplier '{supplier.supplier_name}' ({supplier.supplier_code}) is currently inactive.",
            )
        )
    else:
        gst_note = (
            f" GSTIN {supplier.gstin} recorded (format check only)."
            if supplier.gstin
            else " No GSTIN on file."
        )
        results.append(
            (
                "supplier_verification",
                "Passed",
                f"Supplier '{supplier.supplier_name}' ({supplier.supplier_code}) is active in the internal registry.{gst_note}",
            )
        )

    # 3. Duplicate invoice detection
    duplicate = find_duplicate_invoice(
        supplier_id=invoice.supplier_id,
        invoice_number=invoice.invoice_number,
        exclude_invoice_id=invoice.id,
    )
    if duplicate:
        results.append(
            (
                "duplicate_detection",
                "Failed",
                f"Duplicate Invoice Detected: Matches existing invoice '{duplicate.invoice_number}' (ID #{duplicate.id}, Status: {duplicate.status}).",
            )
        )
    else:
        results.append(
            (
                "duplicate_detection",
                "Passed",
                f"No duplicate found for normalized invoice number '{invoice.normalized_invoice_number}' under this supplier.",
            )
        )

    # 4. Amount verification (Decimal comparison)
    calc_subtotal, calc_tax, calc_grand = recalculate_invoice_totals(invoice)
    invoice.subtotal = calc_subtotal
    invoice.tax_amount = calc_tax
    invoice.grand_total = calc_grand

    submitted_sub = (
        round_money(to_decimal(invoice.submitted_subtotal))
        if invoice.submitted_subtotal is not None
        else calc_subtotal
    )
    submitted_tax = (
        round_money(to_decimal(invoice.submitted_tax_amount))
        if invoice.submitted_tax_amount is not None
        else calc_tax
    )
    submitted_grand = (
        round_money(to_decimal(invoice.submitted_grand_total))
        if invoice.submitted_grand_total is not None
        else calc_grand
    )

    mismatches: list[str] = []
    if calc_grand < Decimal("0"):
        mismatches.append("Calculated grand total cannot be negative.")
    if abs(calc_subtotal - submitted_sub) > tolerance:
        mismatches.append(
            f"Subtotal mismatch (calculated {calc_subtotal:.2f} vs submitted {submitted_sub:.2f})."
        )
    if abs(calc_tax - submitted_tax) > tolerance:
        mismatches.append(
            f"Tax mismatch (calculated {calc_tax:.2f} vs submitted {submitted_tax:.2f})."
        )
    if abs(calc_grand - submitted_grand) > tolerance:
        mismatches.append(
            f"Grand total mismatch (calculated {calc_grand:.2f} vs submitted {submitted_grand:.2f})."
        )

    if mismatches:
        results.append(
            (
                "amount_verification",
                "Requires Manual Review",
                "Amount Mismatch – Manual Review Required. " + " ".join(mismatches),
            )
        )
    else:
        results.append(
            (
                "amount_verification",
                "Passed",
                (
                    f"Calculation verified (Subtotal: {calc_subtotal:.2f}, "
                    f"Tax: {calc_tax:.2f}, Grand Total: {calc_grand:.2f}, "
                    f"Tolerance: ±{tolerance:.2f})."
                ),
            )
        )

    # 5. Tax rate advisory check (standard GST slabs: 0, 5, 12, 18, 28%)
    non_standard_rates: list[str] = []
    for idx, item in enumerate(invoice.items, start=1):
        rate = to_decimal(item.tax_rate, Decimal("0"))
        if Decimal("0") <= rate <= Decimal("100") and rate not in STANDARD_GST_RATES:
            non_standard_rates.append(f"Item #{idx}: {rate}%")

    if non_standard_rates:
        results.append(
            (
                "tax_rate_check",
                "Warning",
                "Non-standard GST slab detected ("
                + ", ".join(non_standard_rates)
                + "). Confirm applicable tax rate before approval.",
            )
        )
    else:
        results.append(
            (
                "tax_rate_check",
                "Passed",
                "All line item tax rates match standard GST slabs (0%, 5%, 12%, 18%, 28%).",
            )
        )

    # Replace previous verification records for this invoice
    VerificationResult.query.filter_by(invoice_id=invoice.id).delete()
    stored_results: list[VerificationResult] = []
    for check_type, status, message in results:
        vr = VerificationResult(
            invoice_id=invoice.id,
            check_type=check_type,
            result_status=status,
            message=message,
        )
        db.session.add(vr)
        stored_results.append(vr)

    statuses = {r[1] for r in results}
    has_blocking = "Failed" in statuses or "Requires Manual Review" in statuses
    if "Failed" in statuses:
        overall = "Failed"
    elif "Requires Manual Review" in statuses:
        overall = "Requires Manual Review"
    elif "Warning" in statuses:
        overall = "Warning"
    else:
        overall = "Passed"

    previous_status = invoice.status
    if update_status and invoice.status in {"Draft", "Submitted", "Needs Review", "Pending Approval"}:
        invoice.status = "Needs Review" if has_blocking else "Pending Approval"

    if actor:
        log_audit(
            user=actor,
            action="INVOICE_VERIFIED",
            entity_type="invoice",
            entity_id=invoice.id,
            description=(
                f"Invoice '{invoice.invoice_number}' verified: overall={overall}. "
                f"Status changed from '{previous_status}' to '{invoice.status}'."
            ),
        )

    db.session.commit()

    return {
        "invoice_id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "overall_status": overall,
        "invoice_status": invoice.status,
        "calculated_totals": {
            "subtotal": float(calc_subtotal),
            "tax_amount": float(calc_tax),
            "grand_total": float(calc_grand),
        },
        "submitted_totals": {
            "subtotal": float(submitted_sub),
            "tax_amount": float(submitted_tax),
            "grand_total": float(submitted_grand),
        },
        "results": [r.to_dict() for r in stored_results],
    }
