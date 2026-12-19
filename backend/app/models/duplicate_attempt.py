"""Duplicate invoice submission attempt tracking model."""

from datetime import datetime, timezone

from . import db


class DuplicateAttempt(db.Model):
    __tablename__ = "duplicate_attempts"

    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(
        db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True
    )
    submitted_invoice_number = db.Column(db.String(80), nullable=False)
    normalized_invoice_number = db.Column(db.String(80), nullable=False, index=True)
    existing_invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id"), nullable=True
    )
    submitted_amount = db.Column(db.Numeric(14, 2), nullable=True)
    attempted_by = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    attempted_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True
    )

    supplier = db.relationship("Supplier", lazy="joined")
    existing_invoice = db.relationship("Invoice", lazy="joined")
    user = db.relationship("User", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.supplier_name if self.supplier else None,
            "submitted_invoice_number": self.submitted_invoice_number,
            "normalized_invoice_number": self.normalized_invoice_number,
            "existing_invoice_id": self.existing_invoice_id,
            "existing_invoice_number": (
                self.existing_invoice.invoice_number if self.existing_invoice else None
            ),
            "submitted_amount": (
                float(self.submitted_amount)
                if self.submitted_amount is not None
                else None
            ),
            "attempted_by": self.attempted_by,
            "attempted_by_name": self.user.name if self.user else None,
            "attempted_at": self.attempted_at.isoformat() if self.attempted_at else None,
        }
