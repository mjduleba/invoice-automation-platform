"""Async engine, session factory and the request-scoped session dependency."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# Sized for Postgres max_connections=20 shared by 2 envs x up to 2 instances
POOL_SIZE = 3
POOL_MAX_OVERFLOW = 2
# Seconds to wait for a new connection before failing (keeps health checks fast)
CONNECT_TIMEOUT_SECONDS = 5


def create_db_engine(database_url: str) -> AsyncEngine:
    """Create the app's async engine; no connection is opened until first use.

    Args:
        database_url: postgresql+asyncpg URL.

    Raises:
        sqlalchemy.exc.ArgumentError: URL is malformed.

    Returns:
        Pooled AsyncEngine.
    """
    return create_async_engine(
        database_url,
        pool_size=POOL_SIZE,
        max_overflow=POOL_MAX_OVERFLOW,
        # Cloud Run instances idle for long stretches; drop dead connections
        pool_pre_ping=True,
        connect_args={
            "timeout": CONNECT_TIMEOUT_SECONDS,
            "server_settings": {"application_name": "invoicing-web"},
        },
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Build the session factory bound to an engine.

    Args:
        engine: Engine sessions connect through.

    Raises:
        None.

    Returns:
        Factory producing AsyncSessions that keep attributes loaded after commit.
    """
    # expire_on_commit=False: async code can't lazy-reload expired attributes
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a session for one request; uncommitted work is rolled back on close.

    Services call `await session.commit()` themselves when their work is done.

    Args:
        request: Current request; its app holds the session factory.

    Raises:
        None.

    Returns:
        AsyncSession, closed after the request.
    """
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session


# Route parameter type: `session: SessionDep`
SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def set_acting_user(session: AsyncSession, user_id: int) -> None:
    """Record who is making changes, for the audit trigger, until the transaction ends.

    Must run inside each transaction that writes audited rows (it resets on commit).

    Args:
        session: Session whose current transaction gets the setting.
        user_id: app_user.id of the acting user.

    Raises:
        sqlalchemy.exc.DBAPIError: The statement fails.

    Returns:
        None.
    """
    # set_config(..., true) is SET LOCAL with a bind parameter
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user_id)},
    )
