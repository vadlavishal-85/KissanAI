"""Sarvam AI multilingual Voice Assistant endpoints (/api/v1/voice/*)."""

from fastapi import APIRouter, File, Form, UploadFile

from ..core.config import settings
from ..schemas.common import APIResponse, ErrorResponse
from ..schemas.voice import (
    STTResponseData,
    TTSRequest,
    TTSResponseData,
    VoiceServiceStatusData,
)
from ..services.sarvam_translation_service import is_sarvam_configured
from ..services.sarvam_voice_service import (
    get_voice_supported_languages,
    synthesize_speech,
    transcribe_audio,
)

router = APIRouter(tags=["Voice Assistant"])


@router.get(
    "/voice/status",
    response_model=APIResponse[VoiceServiceStatusData],
    summary="Sarvam AI Voice Assistant configuration status (no secrets exposed)",
)
async def voice_status() -> APIResponse[VoiceServiceStatusData]:
    data = VoiceServiceStatusData(
        configured=is_sarvam_configured(settings),
        stt_provider="sarvam",
        stt_model=settings.SARVAM_STT_MODEL,
        tts_provider="sarvam",
        tts_model=settings.SARVAM_TTS_MODEL,
        tts_speaker=settings.SARVAM_TTS_SPEAKER,
        supported_languages=list(get_voice_supported_languages()),
    )
    return APIResponse(status="success", message="Voice assistant status retrieved.", data=data)


@router.post(
    "/voice/stt",
    response_model=APIResponse[STTResponseData],
    summary="Transcribe spoken English, Telugu, or Hindi audio using Sarvam AI saaras:v4",
    responses={422: {"model": ErrorResponse, "description": "Invalid upload payload."}},
)
async def voice_stt(
    file: UploadFile = File(..., description="Recorded audio blob (WAV, WebM, OGG, MP3, M4A)."),
    language: str = Form(default="en-IN", description="Language hint: en-IN, te-IN, hi-IN, or auto."),
) -> APIResponse[STTResponseData]:
    try:
        audio_bytes = await file.read(settings.SARVAM_MAX_AUDIO_BYTES + 1)
        result = await transcribe_audio(
            audio_bytes=audio_bytes,
            filename=file.filename or "recording.webm",
            content_type=file.content_type,
            language=language,
            cfg=settings,
        )
    finally:
        await file.close()
    return APIResponse(status="success", message=result.message, data=result)


@router.post(
    "/voice/tts",
    response_model=APIResponse[TTSResponseData],
    summary="Synthesize natural English, Telugu, or Hindi speech using Sarvam AI bulbul:v3",
    responses={422: {"model": ErrorResponse, "description": "Invalid TTS request."}},
)
async def voice_tts(request: TTSRequest) -> APIResponse[TTSResponseData]:
    result = await synthesize_speech(
        text=request.text,
        language=request.language,
        pace=request.pace,
        speaker=request.speaker,
        cfg=settings,
    )
    return APIResponse(status="success", message=result.message, data=result)
