"""ASGI middleware that tags each request with an ID and writes the access log."""

import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_var

logger = logging.getLogger("app.access")

REQUEST_ID_HEADER = "X-Request-ID"

# W3C traceparent: version-traceid-spanid-flags
_TRACEPARENT_PATTERN = re.compile(r"^[0-9a-f]{2}-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$")
# Google's legacy header: TRACE_ID/SPAN_ID;o=FLAG
_CLOUD_TRACE_PATTERN = re.compile(r"^([0-9a-f]{32})(?:/\d+)?(?:;o=\d)?$")


def resolve_request_id(headers: Headers) -> str:
    """Pick the request ID from Cloud Run's trace headers, or make a new one.

    Args:
        headers: Incoming request headers.

    Raises:
        None.

    Returns:
        32-character lowercase hex ID.
    """
    # Strict patterns keep client-sent junk out of the logs
    traceparent_match = _TRACEPARENT_PATTERN.match(headers.get("traceparent", "").lower())
    if traceparent_match:
        return traceparent_match.group(1)
    cloud_trace_match = _CLOUD_TRACE_PATTERN.match(headers.get("x-cloud-trace-context", "").lower())
    if cloud_trace_match:
        return cloud_trace_match.group(1)
    return uuid.uuid4().hex


class RequestContextMiddleware:
    """Set the request ID context, echo it as a header and log one line per request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Wrap one ASGI request.

        Args:
            scope: ASGI connection scope.
            receive: ASGI receive callable.
            send: ASGI send callable.

        Raises:
            Exception: Re-raises anything the app raised, after logging it.

        Returns:
            None.
        """
        # Only HTTP requests carry request IDs
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = resolve_request_id(Headers(scope=scope))
        context_token = request_id_var.set(request_id)
        started_at = time.perf_counter()
        response_status = 500

        # Capture the status and add the ID header to the response
        async def send_with_request_id(message: Message) -> None:
            nonlocal response_status
            if message["type"] == "http.response.start":
                response_status = message["status"]
                MutableHeaders(scope=message).append(REQUEST_ID_HEADER, request_id)
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            # Logged here while the request ID is still set
            logger.exception("unhandled error")
            raise
        finally:
            # Path only, no query string: search terms can hold client names
            logger.info(
                "request completed",
                extra={
                    "http_method": scope["method"],
                    "path": scope["path"],
                    "status": response_status,
                    "duration_ms": round((time.perf_counter() - started_at) * 1000, 1),
                },
            )
            request_id_var.reset(context_token)
