"""Root router for /api/v1; domain routers are included here."""

from fastapi import APIRouter

from app.core.errors import ERROR_RESPONSES
from app.health.router import router as health_router

API_PREFIX = "/api/v1"

# Every route documents the shared error envelope
api_router = APIRouter(prefix=API_PREFIX, responses=ERROR_RESPONSES)
api_router.include_router(health_router)
