"""Invoice line item model."""

from decimal import Decimal

from . import db


class InvoiceItem(db.Model):
    __tablename__ = "invoice_items"

    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id"), nullable=False, index=True
    )
    description = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("1.00"))
    unit_price = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    tax_rate = db.Column(db.Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    taxable_amount = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    tax_amount = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    total_amount = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))

    invoice = db.relationship("Invoice", back_populates="items")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "invoice_id": self.invoice_id,
            "description": self.description,
            "quantity": float(self.quantity),
            "unit_price": float(self.unit_price),
            "tax_rate": float(self.tax_rate),
            "taxable_amount": float(self.taxable_amount),
            "tax_amount": float(self.tax_amount),
            "total_amount": float(self.total_amount),
        }
