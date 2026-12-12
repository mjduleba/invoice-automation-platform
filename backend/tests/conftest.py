import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from alembic import command
from app.core.config import Environment, Settings
from app.db.session import get_session
from app.main import create_app

# Host the test client sends; must be in allowed_hosts
TEST_HOST = "test"

# Compose's app_test database by default; CI overrides with its own service
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://app:app@localhost:5434/app_test"
)

BACKEND_DIR = Path(__file__).resolve().parent.parent


def make_alembic_config(database_url: str = TEST_DATABASE_URL) -> Config:
    # Point migrations at the test DB and leave app logging alone
    alembic_config = Config(BACKEND_DIR / "alembic.ini")
    alembic_config.attributes["database_url"] = database_url
    alembic_config.attributes["configure_logging"] = False
    return alembic_config


async def run_alembic(command_name: str, *args: str) -> None:
    # Alembic's env.py calls asyncio.run, so it needs a thread without a running loop
    alembic_command = getattr(command, command_name)
    await asyncio.to_thread(alembic_command, make_alembic_config(), *args)


@pytest.fixture
def settings() -> Settings:
    # Ignores any local .env file
    return Settings(
        _env_file=None,
        environment=Environment.TEST,
        allowed_hosts=[TEST_HOST],
        database_url=TEST_DATABASE_URL,
    )


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    application = create_app(settings)
    yield application
    # ASGITransport skips lifespan, so close pooled connections here
    await application.state.engine.dispose()


def make_client(application: FastAPI) -> AsyncClient:
    # Unhandled errors become 500 responses instead of raising into the test
    transport = ASGITransport(app=application, raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url=f"http://{TEST_HOST}")


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with make_client(app) as http_client:
        yield http_client


@pytest.fixture(scope="session")
async def migrated_engine() -> AsyncIterator[AsyncEngine]:
    # Bring the test schema to head once per run
    await run_alembic("upgrade", "head")
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_connection(migrated_engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    # Outer transaction rolled back after each test: nothing persists
    async with migrated_engine.connect() as connection:
        transaction = await connection.begin()
        yield connection
        await transaction.rollback()


@pytest.fixture
async def db_session(db_connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    # Commits inside the code under test become savepoints of the outer transaction
    session = AsyncSession(
        bind=db_connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )
    yield session
    await session.close()


@pytest.fixture
def db_app(app: FastAPI, db_session: AsyncSession) -> FastAPI:
    # Routes share the test's rolled-back session
    async def override_get_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = override_get_session
    return app


@pytest.fixture
async def db_client(db_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with make_client(db_app) as http_client:
        yield http_client
