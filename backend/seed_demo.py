# pyrefly: ignore-errors[unexpected-keyword]
"""Explicit development demo data initializer for InvoiceGuard.

Run manually in development only:
    python seed_demo.py
or:
    flask --app run seed-demo
"""

import os
from datetime import date, timedelta
from decimal import Decimal

from app import create_app
from app.models import (
    Approval,
    AuditLog,
    DuplicateAttempt,
    Invoice,
    InvoiceItem,
    Supplier,
    SystemSetting,
    User,
    db,
)
from app.services.approval_service import approve_invoice, mark_invoice_paid, reject_invoice
from app.services.verification_service import calculate_line_item, run_invoice_verification
from app.utils.decorators import log_audit
from app.utils.validators import normalize_invoice_number, round_money


def _build_invoice(
    number: str,
    supplier: Supplier,
    inv_date: date,
    due_date: date,
    description: str,
    raw_items: list[tuple[str, str, str, str]],
    creator: User,
    submitted_grand_total: str | None = None,
) -> Invoice:
    items = []
    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    for desc, qty_s, price_s, tax_s in raw_items:
        qty = Decimal(qty_s)
        price = Decimal(price_s)
        rate = Decimal(tax_s)
        taxable, tax, total = calculate_line_item(qty, price, rate)
        subtotal += taxable
        tax_total += tax
        items.append(
            InvoiceItem(
                description=desc,
                quantity=qty,
                unit_price=price,
                tax_rate=rate,
                taxable_amount=taxable,
                tax_amount=tax,
                total_amount=total,
            )
        )
    subtotal = round_money(subtotal)
    tax_total = round_money(tax_total)
    grand = round_money(subtotal + tax_total)

    inv = Invoice(
        invoice_number=number,
        normalized_invoice_number=normalize_invoice_number(number),
        supplier_id=supplier.id,
        invoice_date=inv_date,
        due_date=due_date,
        currency="INR",
        description=description,
        subtotal=subtotal,
        tax_amount=tax_total,
        grand_total=grand,
        submitted_grand_total=Decimal(submitted_grand_total) if submitted_grand_total else None,
        status="Draft",
        created_by=creator.id,
        items=items,
    )
    db.session.add(inv)
    db.session.flush()
    log_audit(
        user=creator,
        action="INVOICE_CREATED",
        entity_type="invoice",
        entity_id=inv.id,
        description=f"Invoice '{inv.invoice_number}' created for '{supplier.supplier_name}' (INR {grand:.2f}).",
    )
    db.session.commit()
    return inv


def seed_demo_data() -> bool:
    """Create sample users, suppliers, invoices, verification results, and logs."""
    if User.query.first() is not None:
        return False

    SystemSetting.set_value("allow_finance_supplier_create", "true")

    admin = User(name="Aarav Mehta (Admin)", email="admin@invoiceguard.local", role="admin", is_active=True)
    admin.set_password("Admin@123")

    finance = User(name="Priya Nair (Finance)", email="finance@invoiceguard.local", role="finance", is_active=True)
    finance.set_password("Finance@123")

    approver = User(name="Rohan Kulkarni (Manager)", email="approver@invoiceguard.local", role="approver", is_active=True)
    approver.set_password("Approver@123")

    db.session.add_all([admin, finance, approver])
    db.session.flush()

    suppliers = [
        Supplier(
            supplier_code="SUP-0001",
            supplier_name="Apex Cloud Systems",
            company_name="Apex Cloud Systems Pvt. Ltd.",
            email="billing@apexcloud.example",
            phone="+91-80-4123-7700",
            address="42 Outer Ring Road, Bellandur, Bengaluru, Karnataka 560103",
            gstin="29AABCA1234F1Z5",
            is_active=True,
        ),
        Supplier(
            supplier_code="SUP-0002",
            supplier_name="Meridian Office Supplies",
            company_name="Meridian Stationery & Logistics LLP",
            email="accounts@meridianoffice.example",
            phone="+91-22-2650-8812",
            address="15 Bandra Kurla Complex, Mumbai, Maharashtra 400051",
            gstin="27AABCM5678K1Z2",
            is_active=True,
        ),
        Supplier(
            supplier_code="SUP-0003",
            supplier_name="NovaSec Cyber Solutions",
            company_name="NovaSec Technologies India Pvt. Ltd.",
            email="finance@novasec.example",
            phone="+91-40-6789-4410",
            address="88 HITEC City Phase 2, Hyderabad, Telangana 500081",
            gstin="36AABCN9012M1Z8",
            is_active=True,
        ),
        Supplier(
            supplier_code="SUP-0004",
            supplier_name="Legacy Print House",
            company_name="Legacy Print House (Suspended Vendor)",
            email="oldvendor@legacyprint.example",
            phone="+91-11-4090-1122",
            address="12 Connaught Place, New Delhi 110001",
            gstin="07AABCL3456P1Z4",
            is_active=False,
        ),
    ]
    db.session.add_all(suppliers)
    db.session.flush()

    for sup in suppliers:
        log_audit(
            user=admin,
            action="SUPPLIER_CREATED",
            entity_type="supplier",
            entity_id=sup.id,
            description=f"Registered supplier '{sup.supplier_name}' ({sup.supplier_code}).",
        )
    db.session.commit()

    today = date.today()

    # 1. Paid invoice (3 months ago)
    inv1 = _build_invoice(
        "INV-2026-001",
        suppliers[0],
        today - timedelta(days=95),
        today - timedelta(days=65),
        "Quarterly cloud hosting and managed database instances",
        [("Kubernetes Production Cluster", "1", "85000.00", "18"), ("Automated Backup Storage", "2", "12500.00", "18")],
        finance,
    )
    run_invoice_verification(inv1, actor=finance)
    approve_invoice(inv1, approver, comments="Matches approved Q1 infrastructure PO.")
    mark_invoice_paid(inv1, admin, reference_note="DEMO-UTR-2026-0001 (Academic record only)")

    # 2. Approved invoice (2 months ago)
    inv2 = _build_invoice(
        "INV-2026-002",
        suppliers[1],
        today - timedelta(days=62),
        today - timedelta(days=32),
        "Regional office stationery and ergonomic accessories",
        [("Ergonomic Mesh Chairs", "10", "6500.00", "18"), ("A4 Printing Paper Cartons", "25", "420.00", "12")],
        finance,
    )
    run_invoice_verification(inv2, actor=finance)
    approve_invoice(inv2, approver, comments="Verified against delivery challan #DC-882.")

    # 3. Pending Approval (valid, clean check)
    inv3 = _build_invoice(
        "INV-2026-003",
        suppliers[2],
        today - timedelta(days=18),
        today + timedelta(days=12),
        "Annual vulnerability assessment and endpoint protection renewal",
        [("Endpoint Security Licenses", "50", "1200.00", "18"), ("Penetration Testing Engagement", "1", "45000.00", "18")],
        finance,
    )
    run_invoice_verification(inv3, actor=finance)

    # 4. Pending Approval with Warning (non-standard tax rate 10%)
    inv4 = _build_invoice(
        "INV-2026-004",
        suppliers[0],
        today - timedelta(days=12),
        today + timedelta(days=18),
        "Custom training workshop and DevOps certification vouchers",
        [("DevOps Team Workshop", "1", "35000.00", "10")],
        finance,
    )
    run_invoice_verification(inv4, actor=finance)

    # 5. Needs Review — Amount mismatch
    inv5 = _build_invoice(
        "INV-2026-005",
        suppliers[1],
        today - timedelta(days=9),
        today + timedelta(days=21),
        "Courier and dispatch charges across branches",
        [("Express Logistics Batch", "12", "1850.00", "18")],
        finance,
        submitted_grand_total="28500.00",  # Calculated is 26196.00 -> Mismatch!
    )
    run_invoice_verification(inv5, actor=finance)

    # 6. Needs Review — Inactive supplier
    inv6 = _build_invoice(
        "INV-2026-006",
        suppliers[3],
        today - timedelta(days=6),
        today + timedelta(days=24),
        "Annual report printing services",
        [("Printed Brochures", "500", "45.00", "12")],
        finance,
    )
    run_invoice_verification(inv6, actor=finance)

    # 7. Rejected invoice
    inv7 = _build_invoice(
        "INV-2026-007",
        suppliers[2],
        today - timedelta(days=40),
        today - timedelta(days=10),
        "Unscheduled emergency consulting retainer",
        [("After-hours Support Retainer", "1", "55000.00", "18")],
        finance,
    )
    run_invoice_verification(inv7, actor=finance)
    reject_invoice(inv7, approver, comments="No prior purchase order approved for emergency retainer.")

    # 8. Draft invoice
    _build_invoice(
        "INV-2026-008",
        suppliers[0],
        today - timedelta(days=2),
        today + timedelta(days=28),
        "Staging environment compute top-up (draft awaiting attachment)",
        [("CI/CD Runner Nodes", "4", "4200.00", "18")],
        finance,
    )

    # 9. Sample duplicate submission attempt records
    dup1 = DuplicateAttempt(
        supplier_id=suppliers[0].id,
        submitted_invoice_number="inv-2026-001",
        normalized_invoice_number="INV-2026-001",
        existing_invoice_id=inv1.id,
        submitted_amount=Decimal("129800.00"),
        attempted_by=finance.id,
    )
    dup2 = DuplicateAttempt(
        supplier_id=suppliers[1].id,
        submitted_invoice_number="  INV-2026-002  ",
        normalized_invoice_number="INV-2026-002",
        existing_invoice_id=inv2.id,
        submitted_amount=Decimal("88460.00"),
        attempted_by=finance.id,
    )
    db.session.add_all([dup1, dup2])
    db.session.flush()

    log_audit(
        user=finance,
        action="DUPLICATE_INVOICE_ATTEMPT",
        entity_type="duplicate_attempt",
        entity_id=dup1.id,
        description="Duplicate Invoice Detected: 'inv-2026-001' for Apex Cloud Systems matches INV-2026-001.",
    )
    log_audit(
        user=finance,
        action="DUPLICATE_INVOICE_ATTEMPT",
        entity_type="duplicate_attempt",
        entity_id=dup2.id,
        description="Duplicate Invoice Detected: 'INV-2026-002' for Meridian Office Supplies matches INV-2026-002.",
    )
    db.session.commit()
    return True


if __name__ == "__main__":
    app = create_app(os.environ.get("FLASK_ENV", "development"))
    with app.app_context():
        db.create_all()
        if seed_demo_data():
            print("InvoiceGuard demo data created successfully!")
            print("Demo accounts (LOCAL ACADEMIC USE ONLY):")
            print("  Admin    : admin@invoiceguard.local    / Admin@123")
            print("  Finance  : finance@invoiceguard.local  / Finance@123")
            print("  Approver : approver@invoiceguard.local / Approver@123")
        else:
            print("Database already contains users; demo seeding skipped.")
