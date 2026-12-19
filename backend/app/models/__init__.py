"""Database models package for InvoiceGuard."""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from .user import User  # noqa: E402, F401
from .supplier import Supplier  # noqa: E402, F401
from .invoice import Invoice  # noqa: E402, F401
from .invoice_item import InvoiceItem  # noqa: E402, F401
from .verification_result import VerificationResult  # noqa: E402, F401
from .approval import Approval  # noqa: E402, F401
from .audit_log import AuditLog  # noqa: E402, F401
from .duplicate_attempt import DuplicateAttempt  # noqa: E402, F401
from .system_setting import SystemSetting  # noqa: E402, F401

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
