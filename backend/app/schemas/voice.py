"""Pydantic schemas for KisanAI Sarvam AI multilingual Voice Assistant (/api/v1/voice*)."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

VoiceStatus = Literal[
    "ok",
    "no_speech",
    "provider_disabled",
    "invalid_api_key",
    "rate_limited",
    "quota_exhausted",
    "unsupported_language",
    "audio_too_large",
    "invalid_audio",
    "provider_unavailable",
]


class VoiceServiceStatusData(BaseModel):
    """Non-secret configuration status payload for GET /api/v1/voice/status."""

    model_config = ConfigDict(extra="forbid")

    configured: bool
    stt_provider: str = "sarvam"
    stt_model: str
    tts_provider: str = "sarvam"
    tts_model: str
    tts_speaker: str
    supported_languages: List[str]


class STTResponseData(BaseModel):
    """Speech-to-Text transcript response payload."""

    model_config = ConfigDict(extra="forbid")

    status: VoiceStatus
    transcript: Optional[str] = None
    language_code: str
    detected_language: Optional[str] = None
    model_used: Optional[str] = None
    message: str


class TTSRequest(BaseModel):
    """Text-to-Speech request payload."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=4000)
    language: str = Field(default="en-IN", min_length=2, max_length=10)
    pace: float = Field(default=1.0, ge=0.5, le=2.0)
    speaker: Optional[str] = Field(default=None, max_length=64)

    @field_validator("text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value


class TTSResponseData(BaseModel):
    """Text-to-Speech synthesized audio payload (base64 WAV)."""

    model_config = ConfigDict(extra="forbid")

    status: VoiceStatus
    audio_base64: Optional[str] = None
    audio_mime: str = "audio/wav"
    language_code: str
    model_used: Optional[str] = None
    speaker_used: Optional[str] = None
    cached: bool = False
    message: str
