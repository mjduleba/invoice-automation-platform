"""Enum columns stored as text plus a CHECK constraint (not native Postgres enums)."""

import re
from enum import StrEnum
from typing import Any

from sqlalchemy import Enum
from sqlalchemy.orm import MappedColumn, mapped_column

# Room for longer values later without altering the column
ENUM_COLUMN_LENGTH = 32


def _snake_case(name: str) -> str:
    # BillingMode -> billing_mode
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def enum_column[EnumT: StrEnum](enum_cls: type[EnumT], **column_kwargs: Any) -> MappedColumn[Any]:
    """Map a StrEnum to a varchar column with a CHECK listing its values.

    The CHECK is named ck_<table>_<enum_name>. Adding a value later needs a
    hand-written migration that replaces that constraint; autogenerate won't see it.

    Args:
        enum_cls: StrEnum whose values are stored.
        **column_kwargs: Extra mapped_column options (nullable, default, index...).

    Raises:
        None.

    Returns:
        Mapped column for use as `status: Mapped[Status] = enum_column(Status)`.
    """
    enum_type = Enum(
        enum_cls,
        name=_snake_case(enum_cls.__name__),
        native_enum=False,
        create_constraint=True,
        length=ENUM_COLUMN_LENGTH,
        validate_strings=True,
        # Store the value ("per_event"), not the member name ("PER_EVENT")
        values_callable=lambda members: [member.value for member in members],
    )
    return mapped_column(enum_type, **column_kwargs)
