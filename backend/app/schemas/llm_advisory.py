"""Strict Pydantic schemas for Phase 5 evidence-grounded LLM advisory responses."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models.efficientnet_classifier import CLASS_NAMES
from .prediction import PredictionData
from .retrieval import RetrievalData

AdvisoryLanguage = Literal["en", "hi", "te"]
RequestedLanguage = Literal["auto", "en", "hi", "te"]

AdvisoryOverallStatus = Literal[
    "advisory_generated",
    "abstained_entry_guard",
    "abstained_llm_insufficient",
    "blocked_unsafe_output",
    "provider_unavailable",
    "llm_disabled",
]


class AdviseRequest(BaseModel):
    """Validated text-only request payload for POST /api/v1/advise."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Non-empty agricultural question (English, Hindi, Telugu, or code-mixed).",
    )
    class_index: Optional[int] = Field(
        default=None,
        ge=0,
        le=len(CLASS_NAMES) - 1,
        description="Optional official tomato disease class index filter (0-9).",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Maximum number of approved evidence chunks to retrieve (1-10).",
    )
    language: RequestedLanguage = Field(
        default="auto",
        description="Requested response language: 'auto', 'en', 'hi', or 'te'.",
    )

    @field_validator("query")
    @classmethod
    def check_query_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query must not be empty or whitespace only.")
        return cleaned


class AdvisoryCitation(BaseModel):
    """Verified citation mapped strictly from server-supplied approved evidence."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    source_id: str
    source_title: Optional[str] = None
    section_or_page: str
    source_url: Optional[str] = None


class LLMGeneratedAdvisory(BaseModel):
    """Strict structured JSON schema required from any LLM provider."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["grounded", "insufficient_evidence", "out_of_domain_refusal"]
    language: AdvisoryLanguage
    prediction_explanation: Optional[str] = None
    uncertainty_notice: str
    advisory_summary: str
    observed_symptoms: List[str] = Field(default_factory=list)
    evidence_based_recommendations: List[str] = Field(default_factory=list)
    precautions: List[str] = Field(default_factory=list)
    unsupported_topics: List[str] = Field(default_factory=list)
    cited_chunk_ids: List[str] = Field(default_factory=list)


class SafetyValidationSummary(BaseModel):
    """Audit summary separating entry-guard, provider, safety, and citation checks."""

    model_config = ConfigDict(extra="forbid")

    entry_guard_passed: bool
    entry_guard_reason: str
    llm_called: bool
    provider_used: Optional[str] = None
    output_safety_passed: Optional[bool] = None
    output_safety_indicators: List[str] = Field(default_factory=list)
    citations_verified: bool = False
    dropped_invalid_citations: List[str] = Field(default_factory=list)


class DeterministicEvidenceAdvisory(BaseModel):
    """Structured farmer-facing advisory built deterministically from approved safe_v2 evidence."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal[
        "evidence_fallback",
        "healthy_visual_only",
        "unsupported_disease",
        "insufficient_evidence",
        "gemini_supplement",
    ]
    disease_class_index: Optional[int] = None
    disease_name: Optional[str] = None
    identification_summary: str
    symptoms_note: str
    symptoms: List[str] = Field(default_factory=list)
    causes: List[str] = Field(default_factory=list)
    spread_and_survival: List[str] = Field(default_factory=list)
    favourable_conditions: List[str] = Field(default_factory=list)
    precautions: List[str] = Field(default_factory=list)
    safe_management: List[str] = Field(default_factory=list)
    missing_sections: List[str] = Field(default_factory=list)
    source_notes: List[str] = Field(default_factory=list)
    verified_citations: List[AdvisoryCitation] = Field(default_factory=list)
    evidence_language: AdvisoryLanguage = "en"


class AdvisoryResponseData(BaseModel):
    """Top-level structured advisory payload inside APIResponse.data."""

    model_config = ConfigDict(extra="forbid")

    status: AdvisoryOverallStatus
    language: AdvisoryLanguage
    # A. Model prediction (None for text-only /api/v1/advise flow)
    disease_prediction: Optional[PredictionData] = None
    # B. Retrieved approved evidence and sufficiency status
    retrieval: RetrievalData
    # C. Verified LLM-generated explanation (None when abstained/blocked/disabled/unavailable)
    advisory: Optional[LLMGeneratedAdvisory] = None
    # C2. Deterministic evidence-only structured advisory fallback (no LLM required)
    evidence_advisory: Optional[DeterministicEvidenceAdvisory] = None
    # D. Verified citations traced strictly to approved retrieved chunks
    citations: List[AdvisoryCitation] = Field(default_factory=list)
    # E. Safety validation audit outcome (no reviewer-only internal metadata)
    safety_validation: SafetyValidationSummary
    safety_notice: str
    # F. Optional Sarvam AI translation metadata (never relabels English on failure)
    translation_status: Optional[str] = None
    translation_provider: Optional[str] = None
    translation_note: Optional[str] = None
