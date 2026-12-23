"""audit_log table: one row per change on an audited table, written only by the trigger."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import BigInteger, Index, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin
from app.db.enums import enum_column


class AuditAction(StrEnum):
    """Kind of change recorded."""

    INSERT = "insert"
    UPDATE = "update"
    DELETE = "delete"


class AuditLog(IdMixin, Base):
    """Old and new row snapshots for one change.

    changed_by has no FK to app_user so history survives user changes.
    """

    __tablename__ = "audit_log"
    __table_args__ = (Index(None, "table_name", "row_id", "changed_at"),)

    table_name: Mapped[str]
    row_id: Mapped[int] = mapped_column(BigInteger)
    action: Mapped[AuditAction] = enum_column(AuditAction)
    old_row: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    new_row: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # From the app.user_id transaction setting; null for system or unauthenticated changes
    changed_by: Mapped[int | None] = mapped_column(BigInteger)
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
