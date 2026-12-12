from typing import Any

from app.core.sentry import scrub_event


def test_scrub_event_drops_request_body_query_and_cookies() -> None:
    event: dict[str, Any] = {
        "request": {
            "url": "https://invoices.example.com/api/v1/clients",
            "query_string": "q=Jane+Smith",
            "data": {"display_name": "Jane Smith"},
            "cookies": {"session": "x"},
        }
    }

    scrubbed = scrub_event(event, None)
    assert scrubbed["request"] == {"url": "https://invoices.example.com/api/v1/clients"}
