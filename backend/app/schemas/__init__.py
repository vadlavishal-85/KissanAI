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
from .llm_advisory import (
    AdviseRequest,
    AdvisoryCitation,
    AdvisoryResponseData,
    LLMGeneratedAdvisory,
    SafetyValidationSummary,
)
from .market_prices import (
    MarketCompareData,
    MarketCompareItem,
    MarketFiltersData,
    MarketHistoryData,
    MarketHistoryPoint,
    MarketPriceRecord,
    MarketPricesData,
    PriceSummary,
)
from .prediction import ModelMetadata, PredictionClassScore, PredictionData
from .retrieval import RetrievalData, RetrievalRequest, RetrievedEvidence
from .schemes import SchemesListData, SchemeView

__all__ = [
    "APIResponse",
    "AdviseRequest",
    "AdvisoryCitation",
    "AdvisoryResponseData",
    "DiseaseKnowledgeBase",
    "DiseaseKnowledgeRecord",
    "ErrorResponse",
    "HealthResponse",
    "KnowledgeChunk",
    "LLMGeneratedAdvisory",
    "MarketCompareData",
    "MarketCompareItem",
    "MarketFiltersData",
    "MarketHistoryData",
    "MarketHistoryPoint",
    "MarketPriceRecord",
    "MarketPricesData",
    "ModelMetadata",
    "PredictionClassScore",
    "PredictionData",
    "PriceSummary",
    "RetrievalData",
    "RetrievalRequest",
    "RetrievedEvidence",
    "SafetyValidationSummary",
    "SchemesListData",
    "SchemeView",
    "SimilarDiseaseComparison",
    "SourceRecord",
    "SourceReference",
    "SourceRegistry",
]
