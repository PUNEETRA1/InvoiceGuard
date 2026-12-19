"""Server-side validation helpers using Python Decimal and regex."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")
# Standard Indian GSTIN format (15 alphanumeric chars). Format check ONLY.
GSTIN_REGEX = re.compile(
    r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
)
STANDARD_GST_RATES = {Decimal("0"), Decimal("5"), Decimal("12"), Decimal("18"), Decimal("28")}
TWO_PLACES = Decimal("0.01")


def normalize_invoice_number(invoice_number: str | None) -> str:
    """Normalize invoice numbers for consistent duplicate comparison."""
    if not invoice_number:
        return ""
    cleaned = re.sub(r"\s+", " ", str(invoice_number).strip())
    return cleaned.upper()


def to_decimal(value, default: Decimal | None = None) -> Decimal | None:
    """Safely convert input to Decimal without floating-point inaccuracy."""
    if value is None or value == "":
        return default
    try:
        dec = Decimal(str(value).strip())
        if not dec.is_finite():
            return default
        return dec
    except (InvalidOperation, ValueError, TypeError):
        return default


def round_money(value: Decimal) -> Decimal:
    """Round monetary amount using ROUND_HALF_UP to two decimal places."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def parse_date(value: str | date | None) -> date | None:
    """Parse an ISO YYYY-MM-DD date string."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if not value:
        return None
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def validate_email(email: str | None) -> bool:
    return bool(email and EMAIL_REGEX.match(email.strip()))


def validate_phone(phone: str | None) -> bool:
    return bool(phone and PHONE_REGEX.match(phone.strip()))


def validate_gstin_format(gstin: str | None) -> bool:
    """Validate GSTIN structural format only (does NOT verify government registration)."""
    if not gstin:
        return True
    return bool(GSTIN_REGEX.match(gstin.strip().upper()))


def validate_supplier_payload(data: dict, partial: bool = False) -> tuple[bool, list[str]]:
    errors: list[str] = []

    if not partial or "supplier_name" in data:
        if not str(data.get("supplier_name") or "").strip():
            errors.append("Supplier name is required.")

    if not partial or "email" in data:
        if not validate_email(data.get("email")):
            errors.append("A valid supplier email address is required.")

    if not partial or "phone" in data:
        if not validate_phone(data.get("phone")):
            errors.append("A valid phone number (7-20 digits/symbols) is required.")

    if not partial or "address" in data:
        if not str(data.get("address") or "").strip():
            errors.append("Supplier address is required.")

    if "gstin" in data and data.get("gstin"):
        if not validate_gstin_format(data.get("gstin")):
            errors.append(
                "Invalid GSTIN format. Expected 15-character format (e.g., 27AABCU9603R1ZM). "
                "Note: format validation does not verify government registration."
            )

    return (len(errors) == 0, errors)
