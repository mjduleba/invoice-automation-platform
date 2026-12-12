"""GET /api/v1/health: liveness (database check added with the DB layer).

Not /healthz: Cloud Run reserves some paths ending in "z" and answers them itself.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Health check result; carries no business data."""

    status: Literal["ok"]


@router.get("/health")
async def read_health() -> HealthResponse:
    """Report that the API process is up.

    Args:
        None.

    Raises:
        None.

    Returns:
        HealthResponse with status "ok".
    """
    return HealthResponse(status="ok")
