"""ASGI entry point: `uvicorn app.main:app`."""

from fastapi import FastAPI


def create_app() -> FastAPI:
    """Build the FastAPI application.

    Args:
        None.

    Raises:
        None.

    Returns:
        Configured FastAPI app.
    """
    return FastAPI(title="Service Invoicing API", version="0.1.0")


# Module-level instance for uvicorn
app = create_app()
