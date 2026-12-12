import json
from pathlib import Path

from httpx import AsyncClient
from typer.testing import CliRunner

from app.cli import cli
from app.core.config import Environment, Settings
from app.main import create_app
from tests.conftest import make_client


async def test_health_reports_database_ok(client: AsyncClient) -> None:
    # Uses the app's real session factory against the test database
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_health_returns_503_when_database_unreachable(settings: Settings) -> None:
    # Nothing listens on port 1, so the connection is refused at once
    unreachable_settings = settings.model_copy(
        update={"database_url": "postgresql+asyncpg://app:app@127.0.0.1:1/none"}
    )
    unreachable_app = create_app(unreachable_settings)
    async with make_client(unreachable_app) as unreachable_client:
        response = await unreachable_client.get("/api/v1/health")
    await unreachable_app.state.engine.dispose()

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}


async def test_docs_served_outside_production(client: AsyncClient) -> None:
    # Swagger UI and schema both live under the API prefix
    assert (await client.get("/api/v1/docs")).status_code == 200
    assert (await client.get("/api/v1/openapi.json")).status_code == 200


def test_docs_hidden_in_production(settings: Settings) -> None:
    production_settings = settings.model_copy(update={"environment": Environment.PRODUCTION})
    production_app = create_app(production_settings)
    assert production_app.docs_url is None
    assert production_app.openapi_url is None


def test_openapi_has_error_envelope_and_no_422(settings: Settings) -> None:
    schema = create_app(settings).openapi()
    health_responses = schema["paths"]["/api/v1/health"]["get"]["responses"]

    # Shared error statuses documented; FastAPI's 422 removed
    assert {"400", "403", "404", "409"} <= health_responses.keys()
    assert "422" not in health_responses
    assert "ErrorResponse" in schema["components"]["schemas"]
    assert "HTTPValidationError" not in schema["components"]["schemas"]


def test_cli_export_openapi_writes_schema(tmp_path: Path) -> None:
    output_path = tmp_path / "nested" / "openapi.json"
    result = CliRunner().invoke(cli, ["export-openapi", str(output_path)])

    assert result.exit_code == 0, result.output
    schema = json.loads(output_path.read_text(encoding="utf-8"))
    assert "/api/v1/health" in schema["paths"]
