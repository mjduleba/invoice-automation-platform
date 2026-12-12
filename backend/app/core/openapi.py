"""OpenAPI schema tweaks so the generated TypeScript client matches real responses."""

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

# FastAPI's default validation schemas, unused because validation errors return 400
_UNUSED_VALIDATION_SCHEMAS = ("HTTPValidationError", "ValidationError")


def _strip_default_validation_responses(schema: dict[str, Any]) -> None:
    # Remove the auto-added 422 from every operation
    for path_item in schema.get("paths", {}).values():
        for operation in path_item.values():
            if isinstance(operation, dict):
                operation.get("responses", {}).pop("422", None)

    # Drop the now-unreferenced component schemas
    component_schemas = schema.get("components", {}).get("schemas", {})
    for schema_name in _UNUSED_VALIDATION_SCHEMAS:
        component_schemas.pop(schema_name, None)


def install_openapi(app: FastAPI) -> None:
    """Replace the app's OpenAPI generator with one that omits FastAPI's 422 responses.

    Args:
        app: FastAPI app to configure.

    Raises:
        None.

    Returns:
        None.
    """

    def build_schema() -> dict[str, Any]:
        # Cached after the first build, like FastAPI's default
        if app.openapi_schema is None:
            schema = get_openapi(
                title=app.title,
                version=app.version,
                routes=app.routes,
            )
            _strip_default_validation_responses(schema)
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = build_schema  # type: ignore[method-assign]
