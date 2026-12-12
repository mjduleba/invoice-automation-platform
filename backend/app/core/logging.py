"""JSON logging for Cloud Logging, with request and user IDs on every line."""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

# Per-request context, set by RequestContextMiddleware and auth
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_var: ContextVar[int | None] = ContextVar("user_id", default=None)

# Built-in record attributes plus uvicorn's ANSI duplicate; the rest came from `extra=`
_STANDARD_RECORD_ATTRS = frozenset(
    logging.LogRecord("", 0, "", 0, "", None, None).__dict__.keys()
    | {"message", "asctime", "color_message"}
)

# uvicorn loggers rerouted to the root JSON handler
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


class CloudLoggingJsonFormatter(logging.Formatter):
    """Format records as one JSON object per line, using Cloud Logging's field names."""

    def format(self, record: logging.LogRecord) -> str:
        """Render a record as JSON.

        Args:
            record: Log record to format.

        Raises:
            None.

        Returns:
            Single-line JSON string.
        """
        # Core fields Cloud Logging recognizes
        payload: dict[str, Any] = {
            "severity": record.levelname,
            "message": record.getMessage(),
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "logger": record.name,
            "request_id": request_id_var.get(),
            "user_id": user_id_var.get(),
        }

        # Structured fields passed via `extra=`
        for key, value in record.__dict__.items():
            if key not in _STANDARD_RECORD_ATTRS and not key.startswith("_"):
                payload[key] = value

        # Stack trace for logger.exception
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def configure_logging(log_level: str) -> None:
    """Send all logs, including uvicorn's, to stdout as JSON.

    Args:
        log_level: Root level name, e.g. "INFO".

    Raises:
        None.

    Returns:
        None.
    """
    # Single stdout handler on the root logger
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(CloudLoggingJsonFormatter())
    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(log_level)

    # Drop uvicorn's own handlers so its logs flow through root
    for logger_name in _UVICORN_LOGGERS:
        uvicorn_logger = logging.getLogger(logger_name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True

    # uvicorn's access log includes query strings (client names in search): use ours instead
    logging.getLogger("uvicorn.access").disabled = True
