"""Health-check endpoints for KisanAI."""

from fastapi import APIRouter

from ..core.config import settings
from ..schemas.common import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend health",
    description="Returns the operational status, application name, and API version.",
)
async def health_check() -> HealthResponse:
    """Return service health metadata."""
    return HealthResponse(
        status="healthy",
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
    )
