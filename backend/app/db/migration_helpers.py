"""Helpers for Alembic migrations that attach the audit trigger to a table."""

import re

from alembic import op

# Table names are code constants, but validate anyway since they're spliced into DDL
_SAFE_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


def _checked_table_name(table_name: str) -> str:
    if not _SAFE_IDENTIFIER.match(table_name):
        raise ValueError(f"Unsafe table name: {table_name!r}")
    return table_name


def audit_trigger_sql(table_name: str) -> str:
    """DDL that sends every insert, update and delete on a table to audit_log.

    Args:
        table_name: Lowercase table name with a bigint `id` column.

    Raises:
        ValueError: Table name is not a plain identifier.

    Returns:
        CREATE TRIGGER statement.
    """
    table = _checked_table_name(table_name)
    return (
        f"CREATE TRIGGER audit_{table} "
        f"AFTER INSERT OR UPDATE OR DELETE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION audit_row_change()"
    )


def drop_audit_trigger_sql(table_name: str) -> str:
    """DDL that removes a table's audit trigger.

    Args:
        table_name: Table the trigger was created on.

    Raises:
        ValueError: Table name is not a plain identifier.

    Returns:
        DROP TRIGGER statement.
    """
    table = _checked_table_name(table_name)
    return f"DROP TRIGGER IF EXISTS audit_{table} ON {table}"


def create_audit_trigger(table_name: str) -> None:
    """Attach the audit trigger in a migration's upgrade().

    Args:
        table_name: Table to audit.

    Raises:
        ValueError: Table name is not a plain identifier.

    Returns:
        None.
    """
    op.execute(audit_trigger_sql(table_name))


def drop_audit_trigger(table_name: str) -> None:
    """Remove the audit trigger in a migration's downgrade().

    Args:
        table_name: Table to stop auditing.

    Raises:
        ValueError: Table name is not a plain identifier.

    Returns:
        None.
    """
    op.execute(drop_audit_trigger_sql(table_name))
