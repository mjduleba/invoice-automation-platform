from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tests.conftest import run_alembic


async def test_downgrade_to_base_and_back_to_head(migrated_engine: AsyncEngine) -> None:
    # Every downgrade must undo its upgrade cleanly
    await run_alembic("downgrade", "base")
    async with migrated_engine.connect() as connection:
        tables = await connection.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        functions = await connection.scalars(
            text("SELECT proname FROM pg_proc WHERE proname = 'audit_row_change'")
        )
        assert set(tables) <= {"alembic_version"}
        assert list(functions) == []

    await run_alembic("upgrade", "head")


async def test_models_match_migrations(migrated_engine: AsyncEngine) -> None:
    # alembic check fails when a model changes without a matching migration
    await run_alembic("check")


async def test_extensions_installed(db_session: AsyncSession) -> None:
    extensions = await db_session.scalars(text("SELECT extname FROM pg_extension"))
    assert {"pg_trgm", "btree_gist"} <= set(extensions)
