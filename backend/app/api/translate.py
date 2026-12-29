"""Sarvam AI translation API routes for KisanAI (/api/v1/translate*)."""

from fastapi import APIRouter

from ..core.config import settings
from ..schemas.common import APIResponse, ErrorResponse
from ..schemas.translation import (
    TranslateBatchRequest,
    TranslateBatchResponseData,
    TranslateRequest,
    TranslateResponseData,
    TranslateStatusData,
)
from ..services.sarvam_translation_service import (
    SUPPORTED_LANGUAGE_CODES,
    is_sarvam_configured,
    translate_batch,
    translate_text,
)

router = APIRouter(tags=["Translation"])


@router.get(
    "/translate/status",
    response_model=APIResponse[TranslateStatusData],
    summary="Sarvam AI translation configuration status (no secrets exposed)",
)
async def get_translation_status() -> APIResponse[TranslateStatusData]:
    data = TranslateStatusData(
        configured=is_sarvam_configured(settings),
        provider="sarvam",
        model=settings.SARVAM_TRANSLATE_MODEL,
        supported_languages=list(SUPPORTED_LANGUAGE_CODES),
    )
    return APIResponse(
        status="success",
        message="Sarvam translation status retrieved.",
        data=data,
    )


@router.post(
    "/translate",
    response_model=APIResponse[TranslateResponseData],
    summary="Translate agricultural text between English, Hindi, and Telugu using Sarvam AI",
    responses={422: {"model": ErrorResponse, "description": "Invalid request body."}},
)
async def translate_single(request: TranslateRequest) -> APIResponse[TranslateResponseData]:
    result = await translate_text(
        text=request.text,
        source_language=request.source_language,
        target_language=request.target_language,
        cfg=settings,
    )
    return APIResponse(
        status="success",
        message=result.message,
        data=result,
    )


@router.post(
    "/translate/batch",
    response_model=APIResponse[TranslateBatchResponseData],
    summary="Batch-translate farmer-facing strings using Sarvam AI with caching",
    responses={422: {"model": ErrorResponse, "description": "Invalid request body."}},
)
async def translate_multiple(
    request: TranslateBatchRequest,
) -> APIResponse[TranslateBatchResponseData]:
    result = await translate_batch(
        texts=request.texts,
        source_language=request.source_language,
        target_language=request.target_language,
        cfg=settings,
    )
    return APIResponse(
        status="success",
        message=result.message,
        data=result,
    )
