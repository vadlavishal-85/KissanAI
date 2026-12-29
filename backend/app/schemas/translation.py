"""Pydantic schemas for Sarvam AI multilingual translation endpoints."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

TranslationStatus = Literal[
    "translated",
    "unchanged",
    "provider_disabled",
    "invalid_api_key",
    "rate_limited",
    "quota_exhausted",
    "unsupported_language",
    "provider_unavailable",
]

BatchTranslationStatus = Literal[
    "translated",
    "partial",
    "unchanged",
    "provider_disabled",
    "invalid_api_key",
    "rate_limited",
    "quota_exhausted",
    "unsupported_language",
    "provider_unavailable",
]


class TranslateRequest(BaseModel):
    """Single-text translation request."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=4000)
    source_language: str = Field(default="en-IN", min_length=2, max_length=10)
    target_language: str = Field(..., min_length=2, max_length=10)

    @field_validator("text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value


class TranslateBatchRequest(BaseModel):
    """Batch translation request for structured farmer-facing UI strings."""

    model_config = ConfigDict(extra="forbid")

    texts: List[str] = Field(..., min_length=1, max_length=40)
    source_language: str = Field(default="en-IN", min_length=2, max_length=10)
    target_language: str = Field(..., min_length=2, max_length=10)


class TranslateResponseData(BaseModel):
    """Response payload for POST /api/v1/translate."""

    model_config = ConfigDict(extra="forbid")

    status: TranslationStatus
    translated_text: Optional[str] = None
    source_language_code: str
    target_language_code: str
    model_used: Optional[str] = None
    cached: bool = False
    message: str


class TranslateBatchResponseData(BaseModel):
    """Response payload for POST /api/v1/translate/batch."""

    model_config = ConfigDict(extra="forbid")

    status: BatchTranslationStatus
    translations: List[Optional[str]] = Field(default_factory=list)
    source_language_code: str
    target_language_code: str
    model_used: Optional[str] = None
    cached_count: int = 0
    translated_count: int = 0
    failed_count: int = 0
    message: str


class TranslateStatusData(BaseModel):
    """Non-secret configuration status payload for GET /api/v1/translate/status."""

    model_config = ConfigDict(extra="forbid")

    configured: bool
    provider: str = "sarvam"
    model: str
    supported_languages: List[str]
