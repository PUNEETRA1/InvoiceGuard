"""Business logic for invoice creation, updates, and line item calculations."""

from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from ..models import Invoice, InvoiceItem, Supplier, User, db
from ..utils.decorators import log_audit
from ..utils.validators import (
    normalize_invoice_number,
    parse_date,
    round_money,
    to_decimal,
)
from .duplicate_detection import (
    build_duplicate_error_payload,
    find_duplicate_invoice,
    record_duplicate_attempt,
)
from .verification_service import calculate_line_item, run_invoice_verification


def _validate_and_build_items(raw_items: list) -> tuple[list[InvoiceItem], Decimal, Decimal, Decimal, list[str]]:
    errors: list[str] = []
    if not isinstance(raw_items, list) or len(raw_items) == 0:
        return [], Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), [
            "At least one invoice line item is required."
        ]

    items: list[InvoiceItem] = []
    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")

    for idx, raw in enumerate(raw_items, start=1):
        if not isinstance(raw, dict):
            errors.append(f"Line item #{idx} must be an object.")
            continue

        description = str(raw.get("description") or "").strip()
        quantity = to_decimal(raw.get("quantity"))
        unit_price = to_decimal(raw.get("unit_price"))
        tax_rate = to_decimal(raw.get("tax_rate"), Decimal("0"))

        if not description:
            errors.append(f"Line item #{idx}: description is required.")
        if quantity is None or quantity <= Decimal("0"):
            errors.append(f"Line item #{idx}: quantity must be greater than 0.")
        if unit_price is None or unit_price < Decimal("0"):
            errors.append(f"Line item #{idx}: unit price must be non-negative.")
        if tax_rate is None or tax_rate < Decimal("0") or tax_rate > Decimal("100"):
            errors.append(f"Line item #{idx}: tax rate must be between 0 and 100.")

        if errors:
            continue

        taxable, tax, total = calculate_line_item(quantity, unit_price, tax_rate)
        subtotal += taxable
        tax_total += tax

        items.append(
            InvoiceItem(
                description=description,
                quantity=round_money(quantity),
                unit_price=round_money(unit_price),
                tax_rate=round_money(tax_rate),
                taxable_amount=taxable,
                tax_amount=tax,
                total_amount=total,
            )
        )

    subtotal = round_money(subtotal)
    tax_total = round_money(tax_total)
    grand_total = round_money(subtotal + tax_total)
    return items, subtotal, tax_total, grand_total, errors


def create_invoice(
    data: dict,
    user: User,
    attachment_stored: str | None = None,
    attachment_original: str | None = None,
    auto_submit: bool = False,
) -> tuple[dict | None, dict | None, int]:
    """Create a new invoice with duplicate checking and optional auto-submission.

    Returns: (success_payload, error_payload, http_status)
    """
    errors: list[str] = []

    invoice_number = str(data.get("invoice_number") or "").strip()
    if not invoice_number:
        errors.append("Invoice number is required.")

    raw_supplier_id = data.get("supplier_id")
    supplier_id = None
    try:
        supplier_id = int(raw_supplier_id)
    except (TypeError, ValueError):
        errors.append("A valid supplier must be selected.")

    supplier = db.session.get(Supplier, supplier_id) if supplier_id else None
    if supplier_id and supplier is None:
        errors.append("Selected supplier does not exist.")

    invoice_date = parse_date(data.get("invoice_date"))
    due_date = parse_date(data.get("due_date"))
    if not invoice_date:
        errors.append("A valid invoice date (YYYY-MM-DD) is required.")
    if not due_date:
        errors.append("A valid due date (YYYY-MM-DD) is required.")
    if invoice_date and due_date and due_date < invoice_date:
        errors.append("Due date cannot be earlier than the invoice date.")

    currency = str(data.get("currency") or "INR").strip().upper()
    if len(currency) > 10:
        errors.append("Invalid currency code.")

    items, calc_subtotal, calc_tax, calc_grand, item_errors = _validate_and_build_items(
        data.get("items")
    )
    errors.extend(item_errors)

    # Optional explicitly submitted totals to detect calculation mismatches
    submitted_subtotal = to_decimal(data.get("submitted_subtotal"))
    submitted_tax = to_decimal(data.get("submitted_tax_amount"))
    submitted_grand = to_decimal(data.get("submitted_grand_total"))

    if submitted_grand is not None and submitted_grand < Decimal("0"):
        errors.append("Submitted grand total cannot be negative.")

    if errors:
        return None, {"error": "Validation failed", "details": errors}, 400

    # Check duplicate before attempting insert
    existing = find_duplicate_invoice(supplier_id, invoice_number)
    if existing is not None:
        attempt = record_duplicate_attempt(
            supplier_id=supplier_id,
            submitted_invoice_number=invoice_number,
            existing_invoice=existing,
            submitted_amount=submitted_grand if submitted_grand is not None else calc_grand,
            user=user,
        )
        return None, build_duplicate_error_payload(existing, attempt), 409

    normalized = normalize_invoice_number(invoice_number)
    invoice = Invoice(
        invoice_number=invoice_number,
        normalized_invoice_number=normalized,
        supplier_id=supplier_id,
        invoice_date=invoice_date,
        due_date=due_date,
        currency=currency,
        description=str(data.get("description") or "").strip(),
        subtotal=calc_subtotal,
        tax_amount=calc_tax,
        grand_total=calc_grand,
        submitted_subtotal=round_money(submitted_subtotal) if submitted_subtotal is not None else None,
        submitted_tax_amount=round_money(submitted_tax) if submitted_tax is not None else None,
        submitted_grand_total=round_money(submitted_grand) if submitted_grand is not None else None,
        status="Draft",
        attachment_path=attachment_stored,
        attachment_original_name=attachment_original,
        created_by=user.id,
        items=items,
    )

    try:
        db.session.add(invoice)
        db.session.flush()
        log_audit(
            user=user,
            action="INVOICE_CREATED",
            entity_type="invoice",
            entity_id=invoice.id,
            description=(
                f"Invoice '{invoice.invoice_number}' created for supplier "
                f"'{supplier.supplier_name}' with calculated total {invoice.currency} {calc_grand:.2f}."
            ),
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = find_duplicate_invoice(supplier_id, invoice_number)
        attempt = record_duplicate_attempt(
            supplier_id=supplier_id,
            submitted_invoice_number=invoice_number,
            existing_invoice=existing,
            submitted_amount=submitted_grand if submitted_grand is not None else calc_grand,
            user=user,
        )
        return None, build_duplicate_error_payload(existing, attempt), 409

    verification = None
    if auto_submit:
        invoice.status = "Submitted"
        db.session.commit()
        verification = run_invoice_verification(invoice, actor=user, update_status=True)

    payload = {"message": "Invoice created successfully.", "invoice": invoice.to_dict(include_details=True)}
    if verification is not None:
        payload["verification"] = verification
    return payload, None, 201


def update_invoice(invoice: Invoice, data: dict, user: User) -> tuple[dict | None, dict | None, int]:
    """Update an editable invoice (Draft or Needs Review)."""
    if invoice.status not in {"Draft", "Needs Review"}:
        return (
            None,
            {
                "error": f"Invoices in '{invoice.status}' status cannot be edited."
            },
            400,
        )

    errors: list[str] = []
    new_number = str(data.get("invoice_number", invoice.invoice_number) or "").strip()
    if not new_number:
        errors.append("Invoice number is required.")

    new_supplier_id = invoice.supplier_id
    if "supplier_id" in data:
        try:
            new_supplier_id = int(data["supplier_id"])
        except (TypeError, ValueError):
            errors.append("Invalid supplier ID.")
        else:
            if db.session.get(Supplier, new_supplier_id) is None:
                errors.append("Selected supplier does not exist.")

    new_invoice_date = parse_date(data.get("invoice_date", invoice.invoice_date))
    new_due_date = parse_date(data.get("due_date", invoice.due_date))
    if not new_invoice_date:
        errors.append("Valid invoice date is required.")
    if not new_due_date:
        errors.append("Valid due date is required.")
    if new_invoice_date and new_due_date and new_due_date < new_invoice_date:
        errors.append("Due date cannot be earlier than invoice date.")

    new_items = None
    calc_subtotal = invoice.subtotal
    calc_tax = invoice.tax_amount
    calc_grand = invoice.grand_total
    if "items" in data:
        new_items, calc_subtotal, calc_tax, calc_grand, item_errors = _validate_and_build_items(
            data.get("items")
        )
        errors.extend(item_errors)

    if errors:
        return None, {"error": "Validation failed", "details": errors}, 400

    existing = find_duplicate_invoice(
        new_supplier_id, new_number, exclude_invoice_id=invoice.id
    )
    if existing is not None:
        attempt = record_duplicate_attempt(
            supplier_id=new_supplier_id,
            submitted_invoice_number=new_number,
            existing_invoice=existing,
            submitted_amount=to_decimal(data.get("submitted_grand_total")) or calc_grand,
            user=user,
        )
        return None, build_duplicate_error_payload(existing, attempt), 409

    invoice.invoice_number = new_number
    invoice.normalized_invoice_number = normalize_invoice_number(new_number)
    invoice.supplier_id = new_supplier_id
    invoice.invoice_date = new_invoice_date
    invoice.due_date = new_due_date
    if "currency" in data and data["currency"]:
        invoice.currency = str(data["currency"]).strip().upper()[:10]
    if "description" in data:
        invoice.description = str(data["description"] or "").strip()

    if new_items is not None:
        invoice.items.clear()
        for item in new_items:
            invoice.items.append(item)
        invoice.subtotal = calc_subtotal
        invoice.tax_amount = calc_tax
        invoice.grand_total = calc_grand

    for field in ("submitted_subtotal", "submitted_tax_amount", "submitted_grand_total"):
        if field in data:
            val = to_decimal(data.get(field))
            setattr(invoice, field, round_money(val) if val is not None else None)

    try:
        log_audit(
            user=user,
            action="INVOICE_UPDATED",
            entity_type="invoice",
            entity_id=invoice.id,
            description=f"Invoice '{invoice.invoice_number}' updated (Status: {invoice.status}).",
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = find_duplicate_invoice(
            new_supplier_id, new_number, exclude_invoice_id=invoice.id
        )
        attempt = record_duplicate_attempt(
            supplier_id=new_supplier_id,
            submitted_invoice_number=new_number,
            existing_invoice=existing,
            submitted_amount=calc_grand,
            user=user,
        )
        return None, build_duplicate_error_payload(existing, attempt), 409

    return {"message": "Invoice updated successfully.", "invoice": invoice.to_dict(include_details=True)}, None, 200
