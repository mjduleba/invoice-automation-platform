import json
import logging
import sys

from app.core.logging import CloudLoggingJsonFormatter, request_id_var, user_id_var


def make_record(message: str, **extra: object) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.WARNING, __file__, 1, message, None, None)
    record.__dict__.update(extra)
    return record


def test_formats_cloud_logging_fields_with_context() -> None:
    request_token = request_id_var.set("abc123")
    user_token = user_id_var.set(7)
    try:
        payload = json.loads(CloudLoggingJsonFormatter().format(make_record("hello")))
    finally:
        request_id_var.reset(request_token)
        user_id_var.reset(user_token)

    assert payload["severity"] == "WARNING"
    assert payload["message"] == "hello"
    assert payload["logger"] == "app.test"
    assert payload["request_id"] == "abc123"
    assert payload["user_id"] == 7


def test_includes_extra_fields() -> None:
    payload = json.loads(CloudLoggingJsonFormatter().format(make_record("done", status=201)))
    assert payload["status"] == 201


def test_includes_exception_trace() -> None:
    record = make_record("failed")
    try:
        raise ValueError("boom")
    except ValueError:
        record.exc_info = sys.exc_info()

    payload = json.loads(CloudLoggingJsonFormatter().format(record))
    assert "ValueError: boom" in payload["exception"]


def test_drops_uvicorn_color_message() -> None:
    record = make_record("started", color_message="\x1b[36mstarted\x1b[0m")
    payload = json.loads(CloudLoggingJsonFormatter().format(record))
    assert "color_message" not in payload
