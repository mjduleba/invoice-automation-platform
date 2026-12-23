"""Extensions and audit trail

Revision ID: 0001
Revises:
Create Date: 2026-12-12 14:53:16.331376

- pg_trgm (client search) and btree_gist (agreement overlap constraint)
- audit_log table and the audit_row_change() trigger function
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# Revision identifiers used by Alembic
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Trigger function shared by every audited table (attached via migration_helpers).
# Reads the acting user from SET LOCAL app.user_id; skips updates that change nothing.
AUDIT_ROW_CHANGE_FUNCTION = """
CREATE FUNCTION audit_row_change() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    acting_user_id bigint := NULLIF(current_setting('app.user_id', true), '')::bigint;
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_log (table_name, row_id, action, old_row, new_row, changed_by)
        VALUES (TG_TABLE_NAME, NEW.id, 'insert', NULL, to_jsonb(NEW), acting_user_id);
    ELSIF TG_OP = 'UPDATE' THEN
        IF to_jsonb(OLD) IS DISTINCT FROM to_jsonb(NEW) THEN
            INSERT INTO audit_log (table_name, row_id, action, old_row, new_row, changed_by)
            VALUES (TG_TABLE_NAME, NEW.id, 'update', to_jsonb(OLD), to_jsonb(NEW), acting_user_id);
        END IF;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit_log (table_name, row_id, action, old_row, new_row, changed_by)
        VALUES (TG_TABLE_NAME, OLD.id, 'delete', to_jsonb(OLD), NULL, acting_user_id);
    END IF;
    RETURN NULL;
END;
$$
"""


def upgrade() -> None:
    """Apply this revision."""
    # Trusted extensions: the database owner can create them without superuser
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("table_name", sa.Text(), nullable=False),
        sa.Column("row_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "action",
            sa.Enum(
                "insert",
                "update",
                "delete",
                name="audit_action",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("old_row", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_row", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("changed_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_log")),
    )
    op.create_index(
        op.f("ix_audit_log_table_name_row_id_changed_at"),
        "audit_log",
        ["table_name", "row_id", "changed_at"],
        unique=False,
    )

    op.execute(AUDIT_ROW_CHANGE_FUNCTION)


def downgrade() -> None:
    """Revert this revision."""
    op.execute("DROP FUNCTION IF EXISTS audit_row_change()")
    op.drop_index(op.f("ix_audit_log_table_name_row_id_changed_at"), table_name="audit_log")
    op.drop_table("audit_log")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
