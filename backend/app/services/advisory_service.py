"""Unified prediction-to-retrieval orchestration service for KisanAI (no LLM generation)."""

import logging
from typing import Optional

from ..core.config import settings
from ..models.efficientnet_classifier import CLASS_NAMES
from ..schemas.advisory import AnalyzeData
from ..schemas.retrieval import RetrievalData, RetrievalRequest
from .embedding_service import EmbeddingService, get_embedding_service
from .prediction_service import predict_leaf_disease, validate_image_pipeline
from .retrieval_service import (
    RETRIEVAL_DISCLAIMER,
    SUPPORTED_EVIDENCE_CLASSES,
    RetrievalServiceError,
    retrieve_evidence,
)
from .vector_store import ChromaVectorStore, get_vector_store

logger = logging.getLogger(__name__)

ANALYSIS_DISCLAIMER = (
    "Softmax confidence is a relative model score, not a calibrated probability or "
    "confirmed diagnosis. Retrieval similarity scores reflect vector closeness only, "
    "not factual certainty. Class filtering scopes evidence to the predicted class "
    "but does not fully reject out-of-domain user queries. No pesticide dosage or "
    "automated treatment recommendation is generated. Consult a qualified agricultural "
    "expert before taking critical crop management decisions."
)


def build_default_retrieval_query(disease_name: str) -> str:
    """Build a deterministic internal retrieval query from the predicted disease name."""
    cleaned = disease_name.strip()
    return f"Symptoms, causes, and management of tomato {cleaned}"


def analyze_leaf_image(
    file_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    query: Optional[str] = None,
    top_k: Optional[int] = None,
    embedding_service: Optional[EmbeddingService] = None,
    vector_store: Optional[ChromaVectorStore] = None,
) -> AnalyzeData:
    """Run image prediction followed by server-side class-scoped evidence retrieval."""
    effective_top_k = settings.RETRIEVAL_TOP_K if top_k is None else top_k
    if not 1 <= effective_top_k <= settings.RETRIEVAL_MAX_TOP_K:
        raise RetrievalServiceError(
            f"top_k must be between 1 and {settings.RETRIEVAL_MAX_TOP_K}.",
            status_code=422,
        )

    # Validate format/integrity, Step 2 quality, and optional Step 3 domain gate
    # BEFORE EfficientNet inference or RAG retrieval.
    validate_image_pipeline(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )

    prediction_data = predict_leaf_disease(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )

    # Always derive the retrieval class filter from the server-side prediction result.
    predicted = prediction_data.prediction
    predicted_class_index = predicted.class_index
    predicted_class_name = CLASS_NAMES[predicted_class_index]

    cleaned_query = (query or "").strip()
    if len(cleaned_query) > 1000:
        raise RetrievalServiceError(
            "query must not exceed 1000 characters.",
            status_code=422,
        )

    if cleaned_query:
        query_used = cleaned_query
        query_source = "user"
    else:
        query_used = build_default_retrieval_query(predicted.disease_name)
        query_source = "default_template"

    embedder_name = (
        embedding_service.model_name
        if embedding_service is not None
        else settings.EMBEDDING_MODEL_NAME
    )
    col_name = (
        vector_store.collection_name
        if vector_store is not None
        else settings.CHROMA_COLLECTION_NAME
    )
    dist_metric = (
        vector_store.distance_metric
        if vector_store is not None
        else settings.CHROMA_DISTANCE_METRIC
    )

    # Phase 4.5 Step 4: Stop before retrieval when prediction is uncertain or abstained.
    uncertainty = prediction_data.uncertainty
    if uncertainty is not None and uncertainty.status in ("uncertain", "abstained"):
        analysis_status = (
            "abstained_prediction"
            if uncertainty.status == "abstained"
            else "uncertain_prediction"
        )
        retrieval_data = RetrievalData(
            query=query_used,
            class_index=predicted_class_index,
            class_name=predicted_class_name,
            results=[],
            result_count=0,
            evidence_status="insufficient",
            message=uncertainty.message,
            embedding_model=embedder_name,
            collection_name=col_name,
            distance_metric=dist_metric,
            min_similarity=settings.RETRIEVAL_MIN_SIMILARITY,
            disclaimer=RETRIEVAL_DISCLAIMER,
        )
        return AnalyzeData(
            prediction=prediction_data,
            supported_class=predicted_class_index in SUPPORTED_EVIDENCE_CLASSES,
            query_used=query_used,
            query_source=query_source,
            retrieval=retrieval_data,
            evidence_status="insufficient",
            analysis_status=analysis_status,
            message=uncertainty.message,
            disclaimer=ANALYSIS_DISCLAIMER,
        )

    if predicted_class_index not in SUPPORTED_EVIDENCE_CLASSES:
        # Unsupported class ({2, 3, 6, 9}): skip embedding generation and ChromaDB lookup.
        msg = (
            f"Predicted class {predicted_class_index} ({predicted.disease_name}) does not "
            "currently have approved local evidence in KisanAI's knowledge base. "
            "This result does not confirm that the plant is healthy or that the condition "
            "is harmless. Please consult a qualified agricultural expert."
        )
        retrieval_data = RetrievalData(
            query=query_used,
            class_index=predicted_class_index,
            class_name=predicted_class_name,
            results=[],
            result_count=0,
            evidence_status="insufficient",
            message=msg,
            embedding_model=embedder_name,
            collection_name=col_name,
            distance_metric=dist_metric,
            min_similarity=settings.RETRIEVAL_MIN_SIMILARITY,
            disclaimer=RETRIEVAL_DISCLAIMER,
        )
        return AnalyzeData(
            prediction=prediction_data,
            supported_class=False,
            query_used=query_used,
            query_source=query_source,
            retrieval=retrieval_data,
            evidence_status="insufficient",
            analysis_status="unsupported_class",
            message=msg,
            disclaimer=ANALYSIS_DISCLAIMER,
        )

    store = vector_store if vector_store is not None else get_vector_store()
    embedder = embedding_service if embedding_service is not None else get_embedding_service()

    retrieval_request = RetrievalRequest(
        query=query_used,
        class_index=predicted_class_index,
        top_k=effective_top_k,
    )
    retrieval_data = retrieve_evidence(
        request=retrieval_request,
        embedding_service=embedder,
        vector_store=store,
    )

    if retrieval_data.evidence_status == "sufficient":
        analysis_status = "evidence_retrieved"
        summary_message = (
            f"Predicted {predicted.disease_name} and retrieved "
            f"{retrieval_data.result_count} traceable evidence chunk(s)."
        )
    elif retrieval_data.evidence_status == "empty_index":
        analysis_status = "empty_index"
        summary_message = retrieval_data.message
    elif retrieval_data.query_intent_status == "out_of_domain":
        analysis_status = "out_of_domain_query"
        summary_message = retrieval_data.message
    elif retrieval_data.query_intent_status == "ambiguous":
        analysis_status = "ambiguous_query"
        summary_message = retrieval_data.message
    else:
        analysis_status = "insufficient_evidence"
        summary_message = retrieval_data.message

    return AnalyzeData(
        prediction=prediction_data,
        supported_class=True,
        query_used=query_used,
        query_source=query_source,
        retrieval=retrieval_data,
        evidence_status=retrieval_data.evidence_status,
        analysis_status=analysis_status,
        message=summary_message,
        disclaimer=ANALYSIS_DISCLAIMER,
    )
