
"""Database models package for InvoiceGuard."""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from .user import User
from .supplier import Supplier
from .invoice import Invoice
from .invoice_item import InvoiceItem
from .verification_result import VerificationResult
from .approval import Approval
from .audit_log import AuditLog
from .duplicate_attempt import DuplicateAttempt
from .system_setting import SystemSetting

__all__ = [
    "db",
    "User",
    "Supplier",
    "Invoice",
    "InvoiceItem",
    "VerificationResult",
    "Approval",
    "AuditLog",
    "DuplicateAttempt",
    "SystemSetting",
]
