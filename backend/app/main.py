"""FastAPI application entrypoint for KisanAI."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api import api_router
from .core.config import settings
from .schemas.common import APIResponse, ErrorResponse

logger = logging.getLogger(__name__)


def _http_status_phrase(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "HTTP Error"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized JSON exception handlers to the FastAPI application."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        payload = ErrorResponse(
            status="error",
            error=_http_status_phrase(exc.status_code),
            detail=str(exc.detail) if exc.detail is not None else None,
            status_code=exc.status_code,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        payload = ErrorResponse(
            status="error",
            error="Validation Error",
            detail="Request validation failed. Check your input parameters.",
            status_code=422,
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled exception while processing %s", request.url.path)
        detail = str(exc) if settings.DEBUG else "An unexpected internal error occurred."
        payload = ErrorResponse(
            status="error",
            error="Internal Server Error",
            detail=detail,
            status_code=500,
        )
        return JSONResponse(status_code=500, content=payload.model_dump())


def create_app() -> FastAPI:
    """Create and configure the KisanAI FastAPI application instance."""
    application = FastAPI(
        title=f"{settings.APP_NAME} API",
        description=(
            "Backend API for KisanAI: A Multilingual, Image-Based and "
            "Evidence-Grounded Agricultural Advisory System. "
            "Phase 1 provides the core backend foundation."
        ),
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.API_PREFIX)

    @application.get(
        "/",
        response_model=APIResponse[dict[str, str]],
        tags=["Root"],
        summary="Backend status message",
    )
    async def root() -> APIResponse[dict[str, str]]:
        """Return a welcome message confirming the backend is running."""
        return APIResponse(
            status="success",
            message=f"{settings.APP_NAME} backend is running.",
            data={
                "application": settings.APP_NAME,
                "version": settings.APP_VERSION,
                "docs": "/docs",
                "health": f"{settings.API_PREFIX}/health",
            },
        )

    return application


app = create_app()
