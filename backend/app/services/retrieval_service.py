"""Evidence-grounded RAG retrieval orchestration for KisanAI (no LLM generation)."""

import logging
from typing import List, Optional

from ..core.config import settings
from ..models.efficientnet_classifier import CLASS_NAMES
from ..schemas.retrieval import RetrievalData, RetrievalRequest, RetrievedEvidence
from .embedding_service import (
    EmbeddingDimensionError,
    EmbeddingModelNotFoundError,
    EmbeddingService,
    EmbeddingServiceError,
    get_embedding_service,
)
from .query_ood_service import (
    ContrastiveQueryIntentGate,
    get_query_intent_gate,
)
from .vector_store import (
    ChromaVectorStore,
    VectorStoreError,
    get_vector_store,
    unflatten_chunk_metadata,
)

logger = logging.getLogger(__name__)

# Official classes backed by approved safety-reviewed local evidence vs temporarily unsupported.
# Class 2 (Late Blight) is temporarily unsupported after P0 safety remediation quarantined its
# legacy chemical-bearing chunks; classes 3, 6, and 9 have zero approved local evidence chunks.
SUPPORTED_EVIDENCE_CLASSES: frozenset[int] = frozenset({0, 1, 4, 5, 7, 8})
UNSUPPORTED_EVIDENCE_CLASSES: frozenset[int] = frozenset({2, 3, 6, 9})

RETRIEVAL_DISCLAIMER = (
    "Similarity scores reflect vector closeness between the query and indexed source "
    "chunks, not factual confidence or a confirmed disease diagnosis. Do not treat a "
    "model prediction or retrieved excerpt alone as a verified field recommendation. "
    "Vector retrieval alone does not fully reject out-of-domain queries, and deterministic "
    "content-safety filtering does not replace human review or current regulatory verification."
)


class RetrievalServiceError(RuntimeError):
    """Domain error mapped cleanly to HTTP responses by the retrieval API route."""

    def __init__(self, detail: str, status_code: int = 500) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def cosine_distance_to_similarity(distance: float) -> float:
    """Convert ChromaDB cosine distance (1 - cos_sim) into bounded cosine similarity."""
    similarity = 1.0 - float(distance)
    clamped = max(-1.0, min(1.0, similarity))
    return round(clamped, 6)


def retrieve_evidence(
    request: RetrievalRequest,
    embedding_service: Optional[EmbeddingService] = None,
    vector_store: Optional[ChromaVectorStore] = None,
    min_similarity: Optional[float] = None,
    intent_gate: Optional[ContrastiveQueryIntentGate] = None,
) -> RetrievalData:
    """Embed query, search ChromaDB with optional class filter, and filter by similarity."""
    if request.top_k > settings.RETRIEVAL_MAX_TOP_K:
        raise RetrievalServiceError(
            f"top_k cannot exceed {settings.RETRIEVAL_MAX_TOP_K}.",
            status_code=422,
        )

    store = vector_store if vector_store is not None else get_vector_store()
    embedder = embedding_service if embedding_service is not None else get_embedding_service()
    threshold = (
        settings.RETRIEVAL_MIN_SIMILARITY if min_similarity is None else float(min_similarity)
    )
    class_name = CLASS_NAMES[request.class_index] if request.class_index is not None else None

    if request.class_index is not None and request.class_index in UNSUPPORTED_EVIDENCE_CLASSES:
        return RetrievalData(
            query=request.query,
            class_index=request.class_index,
            class_name=class_name,
            results=[],
            result_count=0,
            evidence_status="insufficient",
            message=(
                f"Approved local evidence is currently unavailable for class "
                f"{request.class_index} ({class_name}). Please consult a qualified "
                "agricultural expert before taking field action."
            ),
            embedding_model=embedder.model_name,
            collection_name=store.collection_name,
            distance_metric=store.distance_metric,
            min_similarity=threshold,
            disclaimer=RETRIEVAL_DISCLAIMER,
        )

    try:
        index_count = store.count()
    except VectorStoreError as exc:
        logger.error("Vector store error during count(): %s", exc)
        raise RetrievalServiceError(
            "Agricultural evidence vector index is currently unavailable.",
            status_code=503,
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error accessing ChromaDB vector store.")
        raise RetrievalServiceError(
            "An error occurred while accessing the evidence index.",
            status_code=500,
        ) from exc

    if index_count == 0:
        return RetrievalData(
            query=request.query,
            class_index=request.class_index,
            class_name=class_name,
            results=[],
            result_count=0,
            evidence_status="empty_index",
            message=(
                "The agricultural knowledge vector index is empty or has not been built yet. "
                "Run scripts/build_vector_index.py after setting up the local embedding model."
            ),
            embedding_model=embedder.model_name,
            collection_name=store.collection_name,
            distance_metric=store.distance_metric,
            min_similarity=threshold,
            disclaimer=RETRIEVAL_DISCLAIMER,
        )

    try:
        query_embedding = embedder.embed_query(request.query)
    except EmbeddingModelNotFoundError as exc:
        logger.error("Embedding model unavailable: %s", exc)
        raise RetrievalServiceError(
            "Local embedding model is not available. Download the configured embedding model "
            "before querying the retrieval service.",
            status_code=503,
        ) from exc
    except (EmbeddingDimensionError, EmbeddingServiceError) as exc:
        logger.error("Embedding generation error: %s", exc)
        raise RetrievalServiceError(
            "Failed to generate query embedding for evidence retrieval.",
            status_code=503,
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error generating query embedding.")
        raise RetrievalServiceError(
            "An unexpected error occurred while processing the query.",
            status_code=500,
        ) from exc

    # Phase 4.5 Step 5: Layered multilingual OOD/intent gate (runs independently of class_index).
    # Automatically active for real E5 embeddings; skipped only for synthetic injected
    # basis-vector encoders unless an explicit `intent_gate` is passed in tests.
    query_intent_status = "not_evaluated"
    query_intent_score: Optional[float] = None
    should_run_intent = settings.QUERY_OOD_FILTER_ENABLED and (
        intent_gate is not None or embedder._injected_encoder is None
    )
    if should_run_intent:
        active_gate = intent_gate if intent_gate is not None else get_query_intent_gate()
        try:
            intent_res = active_gate.evaluate(query_embedding=query_embedding, embedder=embedder)
        except Exception as exc:
            logger.exception("Unexpected error evaluating query intent.")
            raise RetrievalServiceError(
                "An unexpected error occurred while validating query domain relevance.",
                status_code=500,
            ) from exc

        query_intent_status = intent_res.status
        query_intent_score = intent_res.intent_score
        if intent_res.status in ("out_of_domain", "ambiguous"):
            return RetrievalData(
                query=request.query,
                class_index=request.class_index,
                class_name=class_name,
                results=[],
                result_count=0,
                evidence_status="insufficient",
                message=intent_res.message
                or "Query could not be verified as tomato agriculture related.",
                embedding_model=embedder.model_name,
                collection_name=store.collection_name,
                distance_metric=store.distance_metric,
                min_similarity=threshold,
                query_intent_status=intent_res.status,
                query_intent_score=intent_res.intent_score,
                relevance_status="low_relevance",
                disclaimer=RETRIEVAL_DISCLAIMER,
            )

    try:
        hits = store.query(
            query_embedding=query_embedding,
            top_k=request.top_k,
            class_index=request.class_index,
        )
    except VectorStoreError as exc:
        logger.error("Vector search error: %s", exc)
        raise RetrievalServiceError(
            "Agricultural evidence search failed.",
            status_code=503,
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error querying ChromaDB.")
        raise RetrievalServiceError(
            "An unexpected error occurred while searching the evidence index.",
            status_code=500,
        ) from exc

    results: List[RetrievedEvidence] = []
    for hit in hits:
        sim = cosine_distance_to_similarity(hit.distance)
        if sim < threshold:
            continue
        meta = unflatten_chunk_metadata(hit.metadata)
        results.append(
            RetrievedEvidence(
                chunk_id=hit.chunk_id,
                text=hit.text,
                source_id=meta["source_id"],
                source_title=meta["source_title"],
                publisher=meta["publisher"],
                source_url=meta["source_url"],
                publication_date=meta["publication_date"],
                retrieval_date=meta["retrieval_date"],
                section_or_page=meta["section_or_page"],
                class_indices=meta["class_indices"],
                class_names=meta["class_names"],
                distance=round(hit.distance, 6),
                similarity_score=sim,
                evidence_status="sufficient",
            )
        )

    results.sort(key=lambda item: item.similarity_score, reverse=True)

    if not results:
        if request.class_index is not None:
            msg = (
                f"Insufficient relevant evidence found for supported class {request.class_index} "
                f"({class_name}) meeting minimum similarity {threshold:.2f}."
            )
        else:
            msg = (
                f"Insufficient relevant evidence found meeting minimum similarity "
                f"{threshold:.2f}."
            )
        return RetrievalData(
            query=request.query,
            class_index=request.class_index,
            class_name=class_name,
            results=[],
            result_count=0,
            evidence_status="insufficient",
            message=msg,
            embedding_model=embedder.model_name,
            collection_name=store.collection_name,
            distance_metric=store.distance_metric,
            min_similarity=threshold,
            query_intent_status=query_intent_status,
            query_intent_score=query_intent_score,
            relevance_status="low_relevance",
            disclaimer=RETRIEVAL_DISCLAIMER,
        )

    return RetrievalData(
        query=request.query,
        class_index=request.class_index,
        class_name=class_name,
        results=results,
        result_count=len(results),
        evidence_status="sufficient",
        message=f"Retrieved {len(results)} relevant agricultural evidence chunk(s).",
        embedding_model=embedder.model_name,
        collection_name=store.collection_name,
        distance_metric=store.distance_metric,
        min_similarity=threshold,
        query_intent_status=query_intent_status,
        query_intent_score=query_intent_score,
        relevance_status="relevant",
        disclaimer=RETRIEVAL_DISCLAIMER,
    )
