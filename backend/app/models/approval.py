"""Approval decision model for invoice workflow tracking."""

from datetime import datetime, timezone

from . import db


class Approval(db.Model):
    __tablename__ = "approvals"

    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id"), nullable=False, index=True
    )
    approver_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    decision = db.Column(db.String(40), nullable=False, index=True)
    comments = db.Column(db.Text, nullable=True)
    is_override = db.Column(db.Boolean, nullable=False, default=False)
    previous_status = db.Column(db.String(30), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    invoice = db.relationship("Invoice", back_populates="approvals")
    approver = db.relationship("User", back_populates="approvals")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "invoice_id": self.invoice_id,
            "invoice_number": self.invoice.invoice_number if self.invoice else None,
            "approver_id": self.approver_id,
            "approver_name": self.approver.name if self.approver else None,
            "approver_role": self.approver.role if self.approver else None,
            "decision": self.decision,
            "comments": self.comments or "",
            "is_override": self.is_override,
            "previous_status": self.previous_status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
