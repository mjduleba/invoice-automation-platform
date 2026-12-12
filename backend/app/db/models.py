"""Imports every model so Base.metadata is complete for Alembic and tests.

Add each new domain's models module here.
"""

from app.audit.models import AuditLog
from app.db.base import Base

__all__ = ["AuditLog", "Base"]
