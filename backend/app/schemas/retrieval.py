"""Pydantic schemas for KisanAI's Phase 3 RAG evidence retrieval endpoints."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models.efficientnet_classifier import CLASS_NAMES

EvidenceStatus = Literal["sufficient", "insufficient", "empty_index"]
QueryIntentStatus = Literal["in_domain", "out_of_domain", "ambiguous", "not_evaluated"]
RelevanceStatus = Literal["relevant", "low_relevance", "not_evaluated"]


class RetrievalRequest(BaseModel):
    """Validated query payload for POST /api/v1/retrieve."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "What are the symptoms of early blight on tomato leaves?",
                "class_index": 1,
                "top_k": 5,
            }
        }
    )

    query: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Non-empty agricultural search query.",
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
        description="Maximum number of relevant evidence chunks to return (1-10).",
    )

    @field_validator("query")
    @classmethod
    def check_query_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query must not be empty or whitespace only.")
        return cleaned


class RetrievedEvidence(BaseModel):
    """Single retrieved agricultural evidence chunk with full source provenance."""

    chunk_id: str = Field(..., description="Deterministic chunk identifier.")
    text: str = Field(..., description="Retrieved source evidence text.")
    source_id: str = Field(..., description="Registered source identifier.")
    source_title: Optional[str] = Field(default=None, description="Source document title.")
    publisher: Optional[str] = Field(default=None, description="Source publisher/institution.")
    source_url: Optional[str] = Field(default=None, description="Canonical source URL.")
    publication_date: Optional[str] = Field(
        default=None, description="Publication date when verified."
    )
    retrieval_date: Optional[str] = Field(
        default=None, description="ISO retrieval date of the source."
    )
    section_or_page: str = Field(..., description="Page or section provenance label.")
    class_indices: List[int] = Field(
        default_factory=list, description="Official disease class indices tagged on this chunk."
    )
    class_names: List[str] = Field(
        default_factory=list, description="Official disease class labels tagged on this chunk."
    )
    distance: float = Field(
        ..., description="Vector distance returned by ChromaDB (cosine distance: lower is closer)."
    )
    similarity_score: float = Field(
        ...,
        ge=-1.0,
        le=1.0,
        description=(
            "Cosine similarity derived as (1.0 - distance). Measures vector closeness "
            "only, not factual confidence or diagnostic certainty."
        ),
    )
    evidence_status: EvidenceStatus = Field(
        ..., description="Status indicator for this retrieved evidence item."
    )


class RetrievalData(BaseModel):
    """Structured retrieval payload returned inside APIResponse.data."""

    query: str = Field(..., description="Normalized query string.")
    class_index: Optional[int] = Field(
        default=None, description="Requested official disease class index filter, if any."
    )
    class_name: Optional[str] = Field(
        default=None, description="Official class label corresponding to class_index, if any."
    )
    results: List[RetrievedEvidence] = Field(
        default_factory=list, description="Ranked evidence chunks meeting similarity threshold."
    )
    result_count: int = Field(..., ge=0, description="Number of returned evidence chunks.")
    evidence_status: EvidenceStatus = Field(
        ..., description="Overall evidence sufficiency status for the query."
    )
    message: str = Field(
        ..., description="Informative status message (explains empty or insufficient evidence)."
    )
    embedding_model: str = Field(..., description="Configured embedding model identifier.")
    collection_name: str = Field(..., description="ChromaDB collection queried.")
    distance_metric: str = Field(..., description="Vector distance metric used.")
    min_similarity: float = Field(
        ..., description="Minimum cosine similarity threshold applied."
    )
    query_intent_status: QueryIntentStatus = Field(
        default="not_evaluated",
        description="Independent agricultural-intent classification of the query.",
    )
    query_intent_score: Optional[float] = Field(
        default=None,
        description="Contrastive (pos - neg) anchor margin; NOT a calibrated probability.",
    )
    relevance_status: RelevanceStatus = Field(
        default="not_evaluated",
        description="Whether retrieved evidence met minimum similarity/relevance checks.",
    )
    disclaimer: str = Field(
        ...,
        description="Notice distinguishing retrieval similarity from factual confidence or diagnosis.",
    )
