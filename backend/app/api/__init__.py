"""API router aggregation for KisanAI."""

from fastapi import APIRouter

from .analyze import router as analyze_router
from .health import router as health_router
from .predict import router as predict_router
from .retrieve import router as retrieve_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(predict_router, prefix="/v1")
api_router.include_router(retrieve_router, prefix="/v1")
api_router.include_router(analyze_router, prefix="/v1")

__all__ = ["api_router"]
