from typing import Annotated

import pytest
from fastapi import FastAPI, Query
from httpx import AsyncClient

from app.core.errors import (
    AppError,
    ConflictError,
    FieldError,
    NotFoundError,
    PermissionDeniedError,
    ValidationFailedError,
)


@pytest.fixture(autouse=True)
def add_error_routes(app: FastAPI) -> None:
    # Throwaway routes that raise each kind of error
    @app.get("/raise/{kind}")
    async def raise_error(kind: str) -> None:
        errors_by_kind: dict[str, AppError] = {
            "validation": ValidationFailedError(
                "Bad input.", errors=[FieldError(field="email", message="Invalid email.")]
            ),
            "permission": PermissionDeniedError("Not allowed."),
            "not_found": NotFoundError("Client not found."),
            "conflict": ConflictError("Invoice changed.", code="stale_version"),
        }
        raise errors_by_kind[kind]

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("secret internal detail")

    @app.get("/typed")
    async def typed(count: Annotated[int, Query()]) -> None:
        return None


@pytest.mark.parametrize(
    ("kind", "status", "code", "message"),
    [
        ("validation", 400, "validation_error", "Bad input."),
        ("permission", 403, "permission_denied", "Not allowed."),
        ("not_found", 404, "not_found", "Client not found."),
        ("conflict", 409, "stale_version", "Invoice changed."),
    ],
)
async def test_app_errors_map_to_status_and_envelope(
    client: AsyncClient, kind: str, status: int, code: str, message: str
) -> None:
    response = await client.get(f"/raise/{kind}")
    assert response.status_code == status
    assert response.json()["code"] == code
    assert response.json()["message"] == message


async def test_app_error_carries_field_errors(client: AsyncClient) -> None:
    response = await client.get("/raise/validation")
    assert response.json()["errors"] == [{"field": "email", "message": "Invalid email."}]


async def test_request_validation_returns_400_with_fields(client: AsyncClient) -> None:
    response = await client.get("/typed", params={"count": "abc"})
    body = response.json()

    assert response.status_code == 400
    assert body["code"] == "validation_error"
    assert [error["field"] for error in body["errors"]] == ["count"]


async def test_unknown_route_uses_envelope(client: AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Not Found", "errors": []}


async def test_wrong_method_uses_envelope(client: AsyncClient) -> None:
    response = await client.post("/api/v1/health")
    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"


async def test_unhandled_error_returns_generic_500(client: AsyncClient) -> None:
    response = await client.get("/crash")
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    # Internal details never reach the client
    assert "secret internal detail" not in response.text
