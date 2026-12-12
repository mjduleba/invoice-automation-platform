from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import Environment, Settings
from app.main import create_app

# Host the test client sends; must be in allowed_hosts
TEST_HOST = "test"


@pytest.fixture
def settings() -> Settings:
    # Ignores any local .env file
    return Settings(
        _env_file=None,
        environment=Environment.TEST,
        allowed_hosts=[TEST_HOST],
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    # Unhandled errors become 500 responses instead of raising into the test
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url=f"http://{TEST_HOST}") as http_client:
        yield http_client
