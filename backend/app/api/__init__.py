"""API router aggregation for KisanAI."""

from fastapi import APIRouter

from .advise import router as advise_router
from .analyze import router as analyze_router
from .ask_ai import router as ask_ai_router
from .conversations import router as conversations_router
from .health import router as health_router
from .market_prices import router as market_prices_router
from .predict import router as predict_router
from .retrieve import router as retrieve_router
from .schemes import router as schemes_router
from .translate import router as translate_router
from .voice import router as voice_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(predict_router, prefix="/v1")
api_router.include_router(retrieve_router, prefix="/v1")
api_router.include_router(analyze_router, prefix="/v1")
api_router.include_router(advise_router, prefix="/v1")
api_router.include_router(ask_ai_router, prefix="/v1")
api_router.include_router(conversations_router, prefix="/v1")
api_router.include_router(schemes_router, prefix="/v1")
api_router.include_router(market_prices_router, prefix="/v1")
api_router.include_router(translate_router, prefix="/v1")
api_router.include_router(voice_router, prefix="/v1")

__all__ = ["api_router"]
