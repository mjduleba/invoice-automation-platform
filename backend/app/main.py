"""ASGI entry point: `uvicorn app.main:app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.router import API_PREFIX, api_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.openapi import install_openapi
from app.core.sentry import init_sentry
from app.db.session import create_db_engine, create_session_factory


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI application.

    Args:
        settings: Settings to use; loads from the environment when omitted.

    Raises:
        pydantic.ValidationError: Environment settings are invalid.

    Returns:
        Configured FastAPI app.
    """
    settings = settings or get_settings()

    # Process-wide setup: JSON logs and error monitoring
    configure_logging(settings.log_level)
    init_sentry(settings)

    # Engine connects lazily on first query; disposed when the server shuts down
    engine = create_db_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    # Docs live under the API prefix and are hidden in production
    app = FastAPI(
        title="Service Invoicing API",
        version="0.1.0",
        docs_url=f"{API_PREFIX}/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)

    register_exception_handlers(app)

    # Last added runs first: request context wraps the host check so rejects are logged too
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(api_router)
    install_openapi(app)
    return app


# Module-level instance for uvicorn
app = create_app()
