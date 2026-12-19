"""Supplier model for vendor registry management."""

from datetime import datetime, timezone

from . import db


class Supplier(db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)
    supplier_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    supplier_name = db.Column(db.String(150), nullable=False, index=True)
    company_name = db.Column(db.String(180), nullable=True)
    email = db.Column(db.String(180), nullable=False, index=True)
    phone = db.Column(db.String(30), nullable=False)
    address = db.Column(db.Text, nullable=False)
    gstin = db.Column(db.String(20), nullable=True, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    invoices = db.relationship("Invoice", back_populates="supplier", lazy="dynamic")

    def to_dict(self, include_stats: bool = False) -> dict:
        data = {
            "id": self.id,
            "supplier_code": self.supplier_code,
            "supplier_name": self.supplier_name,
            "company_name": self.company_name or self.supplier_name,
            "email": self.email,
            "phone": self.phone,
            "address": self.address,
            "gstin": self.gstin,
            "is_active": self.is_active,
            "status": "Active" if self.is_active else "Inactive",
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_stats:
            data["invoice_count"] = self.invoices.count()
        return data
