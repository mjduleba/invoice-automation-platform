import re

import pytest
from httpx import AsyncClient

from app.core.middleware import REQUEST_ID_HEADER

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
HEX_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


async def test_generates_request_id_when_no_trace_header(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert HEX_ID_PATTERN.match(response.headers[REQUEST_ID_HEADER])


@pytest.mark.parametrize(
    "headers",
    [
        {"traceparent": f"00-{TRACE_ID}-00f067aa0ba902b7-01"},
        {"X-Cloud-Trace-Context": f"{TRACE_ID}/1234567890;o=1"},
        {"X-Cloud-Trace-Context": TRACE_ID.upper()},
    ],
)
async def test_uses_cloud_run_trace_id(client: AsyncClient, headers: dict[str, str]) -> None:
    response = await client.get("/api/v1/health", headers=headers)
    assert response.headers[REQUEST_ID_HEADER] == TRACE_ID


async def test_ignores_malformed_trace_header(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"X-Cloud-Trace-Context": "bad\nvalue"})
    request_id = response.headers[REQUEST_ID_HEADER]
    assert HEX_ID_PATTERN.match(request_id)
    assert request_id != TRACE_ID


async def test_rejects_untrusted_host(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Host": "evil.example.com"})
    assert response.status_code == 400
    # Rejected requests still get an ID for tracing
    assert REQUEST_ID_HEADER in response.headers


async def test_access_log_has_path_but_no_query(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level("INFO", logger="app.access"):
        await client.get("/api/v1/health", params={"q": "Jane Smith"})

    access_record = next(r for r in caplog.records if r.getMessage() == "request completed")
    assert access_record.__dict__["path"] == "/api/v1/health"
    assert access_record.__dict__["status"] == 200
    assert "Jane Smith" not in str(access_record.__dict__)
