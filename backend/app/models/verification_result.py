"""Verification result model storing individual check outcomes."""

from datetime import datetime, timezone

from . import db


class VerificationResult(db.Model):
    __tablename__ = "verification_results"

    VALID_STATUSES = ("Passed", "Failed", "Warning", "Requires Manual Review")

    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id"), nullable=False, index=True
    )
    check_type = db.Column(db.String(60), nullable=False, index=True)
    result_status = db.Column(db.String(40), nullable=False, index=True)
    message = db.Column(db.Text, nullable=False)
    checked_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    invoice = db.relationship("Invoice", back_populates="verification_results")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "invoice_id": self.invoice_id,
            "check_type": self.check_type,
            "result_status": self.result_status,
            "message": self.message,
            "checked_at": self.checked_at.isoformat() if self.checked_at else None,
        }
