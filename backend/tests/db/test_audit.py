import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.audit.models import AuditAction, AuditLog
from app.db.migration_helpers import audit_trigger_sql, drop_audit_trigger_sql
from app.db.session import set_acting_user

SCRATCH_TABLE = "audit_scratch"
CURRENT_USER_SETTING = text("SELECT current_setting('app.user_id', true)")


@pytest.fixture
async def audited_table(db_session: AsyncSession) -> str:
    # Temp table with the audit trigger, dropped when the test's transaction rolls back
    await db_session.execute(
        text(f"CREATE TEMP TABLE {SCRATCH_TABLE} (id bigint PRIMARY KEY, label text)")
    )
    await db_session.execute(text(audit_trigger_sql(SCRATCH_TABLE)))
    return SCRATCH_TABLE


async def fetch_audit_rows(session: AsyncSession) -> list[AuditLog]:
    result = await session.scalars(
        select(AuditLog).where(AuditLog.table_name == SCRATCH_TABLE).order_by(AuditLog.id)
    )
    return list(result)


async def test_records_insert_update_delete_with_acting_user(
    db_session: AsyncSession, audited_table: str
) -> None:
    await set_acting_user(db_session, 42)
    await db_session.execute(text("INSERT INTO audit_scratch VALUES (1, 'before')"))
    await db_session.execute(text("UPDATE audit_scratch SET label = 'after' WHERE id = 1"))
    await db_session.execute(text("DELETE FROM audit_scratch WHERE id = 1"))

    rows = await fetch_audit_rows(db_session)
    assert [row.action for row in rows] == [
        AuditAction.INSERT,
        AuditAction.UPDATE,
        AuditAction.DELETE,
    ]
    assert all(row.row_id == 1 and row.changed_by == 42 for row in rows)

    # Snapshots: insert has only new, update has both, delete has only old
    insert_row, update_row, delete_row = rows
    assert insert_row.old_row is None
    assert insert_row.new_row == {"id": 1, "label": "before"}
    assert update_row.old_row == {"id": 1, "label": "before"}
    assert update_row.new_row == {"id": 1, "label": "after"}
    assert delete_row.old_row == {"id": 1, "label": "after"}
    assert delete_row.new_row is None


async def test_changed_by_is_null_without_acting_user(
    db_session: AsyncSession, audited_table: str
) -> None:
    await db_session.execute(text("INSERT INTO audit_scratch VALUES (1, 'x')"))
    [row] = await fetch_audit_rows(db_session)
    assert row.changed_by is None


async def test_unchanged_update_writes_nothing(
    db_session: AsyncSession, audited_table: str
) -> None:
    await db_session.execute(text("INSERT INTO audit_scratch VALUES (1, 'same')"))
    await db_session.execute(text("UPDATE audit_scratch SET label = 'same' WHERE id = 1"))

    rows = await fetch_audit_rows(db_session)
    assert [row.action for row in rows] == [AuditAction.INSERT]


async def test_acting_user_resets_after_commit(migrated_engine: AsyncEngine) -> None:
    # Same connection throughout: SET LOCAL must not leak into its next transaction
    async with migrated_engine.connect() as connection:
        session = AsyncSession(bind=connection)
        await set_acting_user(session, 7)
        assert await session.scalar(CURRENT_USER_SETTING) == "7"
        await session.commit()
        assert await session.scalar(CURRENT_USER_SETTING) in ("", None)
        await session.close()


async def test_drop_trigger_stops_auditing(db_session: AsyncSession, audited_table: str) -> None:
    await db_session.execute(text(drop_audit_trigger_sql(audited_table)))
    await db_session.execute(text("INSERT INTO audit_scratch VALUES (1, 'x')"))
    assert await fetch_audit_rows(db_session) == []


@pytest.mark.parametrize("table_name", ["Client", "client; DROP TABLE x", "1client", ""])
def test_rejects_unsafe_table_names(table_name: str) -> None:
    with pytest.raises(ValueError, match="Unsafe table name"):
        audit_trigger_sql(table_name)
