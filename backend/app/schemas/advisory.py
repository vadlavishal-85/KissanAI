"""Pydantic schemas for KisanAI's unified prediction-to-retrieval analysis endpoint."""

from typing import Literal

from pydantic import BaseModel, Field

from .prediction import PredictionData
from .retrieval import EvidenceStatus, RetrievalData

AnalysisStatus = Literal[
    "evidence_retrieved",
    "insufficient_evidence",
    "unsupported_class",
    "uncertain_prediction",
    "abstained_prediction",
    "out_of_domain_query",
    "ambiguous_query",
    "empty_index",
]
QuerySource = Literal["user", "default_template"]


class AnalyzeData(BaseModel):
    """Combined prediction and evidence-retrieval payload inside APIResponse.data."""

    prediction: PredictionData = Field(
        ...,
        description="Full EfficientNet-B0 prediction output (prediction, top_predictions, model, disclaimer).",
    )
    supported_class: bool = Field(
        ...,
        description=(
            "True when the server-predicted class belongs to the supported local evidence set "
            "{0, 1, 4, 5, 7, 8}; False for temporarily unsupported classes {2, 3, 6, 9}."
        ),
    )
    query_used: str = Field(
        ...,
        description="Query sent to retrieval (user-supplied or deterministic disease-name template).",
    )
    query_source: QuerySource = Field(
        ...,
        description="Indicates whether query_used came from the user or the default template.",
    )
    retrieval: RetrievalData = Field(
        ...,
        description="Traceable evidence-retrieval payload scoped to the server-predicted class.",
    )
    evidence_status: EvidenceStatus = Field(
        ...,
        description="Overall evidence sufficiency status ('sufficient', 'insufficient', or 'empty_index').",
    )
    analysis_status: AnalysisStatus = Field(
        ...,
        description="High-level workflow outcome for the unified predict-to-retrieve analysis.",
    )
    message: str = Field(
        ...,
        description="Human-readable summary of prediction and evidence availability.",
    )
    disclaimer: str = Field(
        ...,
        description="Combined interpretation, calibration, OOD, and agricultural-advisory notice.",
    )
