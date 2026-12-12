"""Sentry error monitoring, with client personal data kept out (NFR-08)."""

from typing import Any

import sentry_sdk

from app.core.config import Settings

# Request parts that can hold client names, emails or addresses
_REQUEST_KEYS_TO_DROP = ("data", "query_string", "cookies")


def scrub_event(event: Any, hint: Any) -> Any:
    """Strip request bodies, query strings and cookies before an event leaves the app.

    Args:
        event: Sentry event dict.
        hint: Sentry hint (unused).

    Raises:
        None.

    Returns:
        The scrubbed event.
    """
    request_data = event.get("request")
    if isinstance(request_data, dict):
        for key in _REQUEST_KEYS_TO_DROP:
            request_data.pop(key, None)
    return event


def init_sentry(settings: Settings) -> None:
    """Start Sentry when a DSN is configured; otherwise do nothing.

    Args:
        settings: App settings.

    Raises:
        None.

    Returns:
        None.
    """
    if not settings.sentry_dsn:
        return

    # Errors only (tracing off) to stay within the free plan
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment.value,
        traces_sample_rate=None,
        # SDK 3.x replacement for send_default_pii=False: collect nothing that can name a client
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "stack_frame_variables": False,
            "gen_ai": {"inputs": False, "outputs": False},
        },
        # Backstop in case an integration attaches request data anyway
        before_send=scrub_event,
    )
