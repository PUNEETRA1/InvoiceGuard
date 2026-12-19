"""Invoice model with supplier-scoped normalized invoice uniqueness."""

from datetime import datetime, timezone
from decimal import Decimal

from . import db


class Invoice(db.Model):
    __tablename__ = "invoices"
    __table_args__ = (
        db.UniqueConstraint(
            "supplier_id",
            "normalized_invoice_number",
            name="uq_supplier_normalized_invoice",
        ),
        db.Index("ix_invoices_status_date", "status", "invoice_date"),
    )

    VALID_STATUSES = (
        "Draft",
        "Submitted",
        "Needs Review",
        "Pending Approval",
        "Approved",
        "Rejected",
        "Paid",
    )

    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(80), nullable=False, index=True)
    normalized_invoice_number = db.Column(db.String(80), nullable=False, index=True)
    supplier_id = db.Column(
        db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True
    )
    invoice_date = db.Column(db.Date, nullable=False, index=True)
    due_date = db.Column(db.Date, nullable=False)
    currency = db.Column(db.String(10), nullable=False, default="INR")
    description = db.Column(db.Text, nullable=True)

    subtotal = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    tax_amount = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    grand_total = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))

    # Submitted totals allow verification engine to catch arithmetic mismatches
    submitted_subtotal = db.Column(db.Numeric(14, 2), nullable=True)
    submitted_tax_amount = db.Column(db.Numeric(14, 2), nullable=True)
    submitted_grand_total = db.Column(db.Numeric(14, 2), nullable=True)

    status = db.Column(db.String(30), nullable=False, default="Draft", index=True)
    attachment_path = db.Column(db.String(255), nullable=True)
    attachment_original_name = db.Column(db.String(255), nullable=True)
    created_by = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    supplier = db.relationship("Supplier", back_populates="invoices")
    creator = db.relationship("User", back_populates="invoices")
    items = db.relationship(
        "InvoiceItem",
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="InvoiceItem.id",
    )
    verification_results = db.relationship(
        "VerificationResult",
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="VerificationResult.id",
    )
    approvals = db.relationship(
        "Approval",
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="Approval.created_at.desc()",
    )

    def verification_summary(self) -> str:
        """Compute a concise aggregate verification status from stored checks."""
        if not self.verification_results:
            return "Not Verified"
        statuses = {r.result_status for r in self.verification_results}
        if "Failed" in statuses:
            return "Failed"
        if "Requires Manual Review" in statuses:
            return "Requires Manual Review"
        if "Warning" in statuses:
            return "Warning"
        return "Passed"

    def to_dict(self, include_details: bool = False) -> dict:
        data = {
            "id": self.id,
            "invoice_number": self.invoice_number,
            "normalized_invoice_number": self.normalized_invoice_number,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.supplier_name if self.supplier else None,
            "supplier_code": self.supplier.supplier_code if self.supplier else None,
            "supplier_is_active": self.supplier.is_active if self.supplier else False,
            "invoice_date": self.invoice_date.isoformat() if self.invoice_date else None,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "currency": self.currency,
            "description": self.description or "",
            "subtotal": float(self.subtotal) if self.subtotal is not None else 0.0,
            "tax_amount": float(self.tax_amount) if self.tax_amount is not None else 0.0,
            "grand_total": float(self.grand_total) if self.grand_total is not None else 0.0,
            "submitted_subtotal": (
                float(self.submitted_subtotal)
                if self.submitted_subtotal is not None
                else None
            ),
            "submitted_tax_amount": (
                float(self.submitted_tax_amount)
                if self.submitted_tax_amount is not None
                else None
            ),
            "submitted_grand_total": (
                float(self.submitted_grand_total)
                if self.submitted_grand_total is not None
                else None
            ),
            "status": self.status,
            "verification_status": self.verification_summary(),
            "has_attachment": bool(self.attachment_path),
            "attachment_original_name": self.attachment_original_name,
            "created_by": self.created_by,
            "created_by_name": self.creator.name if self.creator else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_details:
            data["supplier"] = self.supplier.to_dict() if self.supplier else None
            data["items"] = [item.to_dict() for item in self.items]
            data["verification_results"] = [
                result.to_dict() for result in self.verification_results
            ]
            data["approvals"] = [approval.to_dict() for approval in self.approvals]
        return data
