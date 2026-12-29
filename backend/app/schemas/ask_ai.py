"""Pydantic schemas for KisanAI general Ask AI endpoint (/api/v1/ask)."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

AskLanguage = Literal["en", "hi", "te"]
AskStatus = Literal[
    "answered",
    "provider_disabled",
    "provider_unavailable",
    "invalid_api_key",
    "rate_limited",
    "out_of_domain",
    "blocked_unsafe",
]


class AskAIRequest(BaseModel):
    """Request body for POST /api/v1/ask."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=1000)
    language: AskLanguage = Field(default="en")

    @field_validator("query")
    @classmethod
    def reject_blank_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query must not be blank")
        return cleaned


class AskSource(BaseModel):
    """Traceable source reference attached to an Ask AI response."""

    model_config = ConfigDict(extra="forbid")

    title: str
    url: Optional[str] = None
    source_type: Literal["live_api", "official_portal", "ai_general"] = "official_portal"


class AskAIResponseData(BaseModel):
    """Concise, farmer-friendly response payload for POST /api/v1/ask."""

    model_config = ConfigDict(extra="forbid")

    status: AskStatus
    language: AskLanguage
    question: str
    category: str
    direct_answer: Optional[str] = None
    key_points: List[str] = Field(default_factory=list)
    practical_recommendation: Optional[str] = None
    sources: List[AskSource] = Field(default_factory=list)
    safety_note: str
    provider_used: Optional[str] = None
    model_used: Optional[str] = None
    translation_status: Optional[str] = None
    translation_provider: Optional[str] = None
    translation_note: Optional[str] = None
    message: str
