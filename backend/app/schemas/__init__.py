"""Reusable Pydantic schemas for KisanAI API responses and knowledge base."""

from .common import APIResponse, ErrorResponse, HealthResponse
from .knowledge import (
    DiseaseKnowledgeBase,
    DiseaseKnowledgeRecord,
    KnowledgeChunk,
    SimilarDiseaseComparison,
    SourceRecord,
    SourceReference,
    SourceRegistry,
)
from .prediction import ModelMetadata, PredictionClassScore, PredictionData

__all__ = [
    "APIResponse",
    "DiseaseKnowledgeBase",
    "DiseaseKnowledgeRecord",
    "ErrorResponse",
    "HealthResponse",
    "KnowledgeChunk",
    "ModelMetadata",
    "PredictionClassScore",
    "PredictionData",
    "SimilarDiseaseComparison",
    "SourceRecord",
    "SourceReference",
    "SourceRegistry",
]
