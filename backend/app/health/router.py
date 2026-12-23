"""GET /api/v1/health: liveness plus a database check, for the uptime monitor.

Not /healthz: Cloud Run reserves some paths ending in "z" and answers them itself.
"""

import asyncio
import logging
from http import HTTPStatus
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionDep

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

# Fail fast so the uptime check sees a 503, not a timeout
DATABASE_CHECK_TIMEOUT_SECONDS = 5

ComponentStatus = Literal["ok", "unavailable"]


class HealthResponse(BaseModel):
    """Health check result; carries no business data."""

    status: ComponentStatus
    database: ComponentStatus


@router.get(
    "/health",
    responses={HTTPStatus.SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
async def read_health(session: SessionDep, response: Response) -> HealthResponse:
    """Report whether the API is up and can reach Postgres.

    Args:
        session: Request database session.
        response: Outgoing response, set to 503 when the database is down.

    Raises:
        None.

    Returns:
        HealthResponse; status "unavailable" with HTTP 503 if the database check fails.
    """
    try:
        async with asyncio.timeout(DATABASE_CHECK_TIMEOUT_SECONDS):
            await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError, TimeoutError) as exc:
        # Error type only: connection errors can echo the database URL
        logger.warning("health check: database unavailable", extra={"error": type(exc).__name__})
        response.status_code = HTTPStatus.SERVICE_UNAVAILABLE
        return HealthResponse(status="unavailable", database="unavailable")

    return HealthResponse(status="ok", database="ok")
