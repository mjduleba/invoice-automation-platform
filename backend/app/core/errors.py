"""API error envelope, app exception types and their handlers."""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

# Body-less statuses must not carry the JSON envelope
_STATUSES_WITHOUT_BODY = frozenset({HTTPStatus.NO_CONTENT, HTTPStatus.NOT_MODIFIED})


class FieldError(BaseModel):
    """One invalid input field."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Body of every error response."""

    code: str
    message: str
    errors: list[FieldError] = []


class AppError(Exception):
    """Base for errors the API turns into an ErrorResponse."""

    status_code: int = HTTPStatus.INTERNAL_SERVER_ERROR
    code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        errors: list[FieldError] | None = None,
    ) -> None:
        """Create an error.

        Args:
            message: Human-readable summary shown to the user.
            code: Machine-readable code; defaults to the class's code.
            errors: Per-field problems, if any.

        Raises:
            None.

        Returns:
            None.
        """
        super().__init__(message)
        self.message = message
        self.code = code or type(self).code
        self.errors = errors or []


class ValidationFailedError(AppError):
    """Input failed a business rule (400)."""

    status_code = HTTPStatus.BAD_REQUEST
    code = "validation_error"


class PermissionDeniedError(AppError):
    """Caller's role may not do this (403)."""

    status_code = HTTPStatus.FORBIDDEN
    code = "permission_denied"


class NotFoundError(AppError):
    """Record does not exist (404)."""

    status_code = HTTPStatus.NOT_FOUND
    code = "not_found"


class ConflictError(AppError):
    """Request clashes with the record's current state (409)."""

    status_code = HTTPStatus.CONFLICT
    code = "conflict"


# Codes for errors raised by FastAPI/Starlette themselves
_HTTP_STATUS_CODES: dict[int, str] = {
    HTTPStatus.BAD_REQUEST: "bad_request",
    HTTPStatus.UNAUTHORIZED: "not_authenticated",
    HTTPStatus.FORBIDDEN: "permission_denied",
    HTTPStatus.NOT_FOUND: "not_found",
    HTTPStatus.METHOD_NOT_ALLOWED: "method_not_allowed",
    HTTPStatus.CONFLICT: "conflict",
    HTTPStatus.TOO_MANY_REQUESTS: "rate_limited",
}

# Documented on every API route so the generated TS client knows the error shape
ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    status: {"model": ErrorResponse, "description": HTTPStatus(status).phrase}
    for status in (
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.NOT_FOUND,
        HTTPStatus.CONFLICT,
    )
}


def _error_json(
    status_code: int,
    body: ErrorResponse,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(body.model_dump(), status_code=status_code, headers=headers)


def _field_path(location: tuple[int | str, ...]) -> str:
    # Drop the "body"/"query"/"path" prefix: ("body", "emails", 0) -> "emails.0"
    parts = location[1:] if len(location) > 1 else location
    return ".".join(str(part) for part in parts)


async def handle_app_error(request: Request, exc: Exception) -> Response:
    """Render an AppError.

    Args:
        request: Current request.
        exc: Raised AppError.

    Raises:
        None.

    Returns:
        JSON error response with the error's status.
    """
    assert isinstance(exc, AppError)  # noqa: S101
    body = ErrorResponse(code=exc.code, message=exc.message, errors=exc.errors)
    return _error_json(exc.status_code, body)


async def handle_request_validation_error(request: Request, exc: Exception) -> Response:
    """Render request validation failures as 400, per the PRD (not FastAPI's 422).

    Args:
        request: Current request.
        exc: Raised RequestValidationError.

    Raises:
        None.

    Returns:
        400 JSON error response listing each bad field.
    """
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    field_errors = [
        FieldError(field=_field_path(tuple(error["loc"])), message=error["msg"])
        for error in exc.errors()
    ]
    body = ErrorResponse(
        code="validation_error",
        message="The request has invalid fields.",
        errors=field_errors,
    )
    return _error_json(HTTPStatus.BAD_REQUEST, body)


async def handle_http_exception(request: Request, exc: Exception) -> Response:
    """Render framework HTTP errors (unknown route, wrong method, bad host) in the envelope.

    Args:
        request: Current request.
        exc: Raised Starlette HTTPException.

    Raises:
        None.

    Returns:
        JSON error response, or an empty one for body-less statuses.
    """
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    # Some statuses forbid a body
    if exc.status_code in _STATUSES_WITHOUT_BODY:
        return Response(status_code=exc.status_code, headers=exc.headers)

    code = _HTTP_STATUS_CODES.get(exc.status_code, "http_error")
    body = ErrorResponse(code=code, message=str(exc.detail))
    return _error_json(exc.status_code, body, headers=exc.headers)


async def handle_unexpected_error(request: Request, exc: Exception) -> Response:
    """Render any unhandled exception as a generic 500; details stay in logs and Sentry.

    Args:
        request: Current request.
        exc: Unhandled exception (already logged by RequestContextMiddleware).

    Raises:
        None.

    Returns:
        500 JSON error response.
    """
    body = ErrorResponse(code="internal_error", message="Something went wrong.")
    return _error_json(HTTPStatus.INTERNAL_SERVER_ERROR, body)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach every error handler to the app.

    Args:
        app: FastAPI app to configure.

    Raises:
        None.

    Returns:
        None.
    """
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_request_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(Exception, handle_unexpected_error)
