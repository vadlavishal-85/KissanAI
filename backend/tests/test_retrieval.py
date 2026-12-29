"""Tests for Phase 3 RAG retrieval schemas, embeddings, ChromaDB store, and API."""

import hashlib
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.models.efficientnet_classifier import CLASS_NAMES
from app.schemas.knowledge import KnowledgeChunk
from app.schemas.retrieval import RetrievalRequest
from app.services.embedding_service import (
    DOCUMENT_PREFIX,
    QUERY_PREFIX,
    EmbeddingDimensionError,
    EmbeddingModelNotFoundError,
    EmbeddingService,
    reset_embedding_service,
    set_embedding_service,
)
from app.services.knowledge_base import compute_chunk_id, compute_text_sha256
from app.services.retrieval_service import (
    cosine_distance_to_similarity,
    retrieve_evidence,
)
from app.services.vector_store import (
    ChromaVectorStore,
    flatten_chunk_metadata,
    reset_vector_store,
    set_vector_store,
    unflatten_chunk_metadata,
)

client = TestClient(app)


def _basis_vector(axis: int, dim: int = 384, secondary_axis: int | None = None, weight: float = 0.0) -> List[float]:
    vec = [0.0] * dim
    vec[axis] = 1.0
    if secondary_axis is not None:
        vec[secondary_axis] = weight
    return vec


class _DeterministicFakeEncoder:
    """Offline deterministic 384-dim encoder that also records received prefixes."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim
        self.calls: List[List[str]] = []

    def __call__(self, texts: List[str]) -> List[List[float]]:
        self.calls.append(list(texts))
        outputs: List[List[float]] = []
        for text in texts:
            low = text.lower()
            if "early blight" in low or "concentric" in low:
                outputs.append(_basis_vector(0, self.dim))
            elif "late blight" in low or "phytophthora" in low:
                outputs.append(_basis_vector(1, self.dim))
            elif "spider mite" in low or "webbing" in low:
                outputs.append(_basis_vector(2, self.dim))
            else:
                outputs.append(_basis_vector(3, self.dim))
        return outputs


def _make_chunk(
    source_id: str,
    section_or_page: str,
    chunk_index: int,
    text: str,
    class_indices: List[int],
    publication_date: str | None = "2014-01",
) -> KnowledgeChunk:
    return KnowledgeChunk(
        chunk_id=compute_chunk_id(source_id, section_or_page, chunk_index),
        source_id=source_id,
        source_title="Sample Tomato Advisory",
        publisher="Test Institute",
        source_url="https://example.org/tomato",
        publication_date=publication_date,
        retrieval_date="2026-12-25",
        license="Test fixture only",
        storage_permission="local_only_no_git",
        class_indices=class_indices,
        class_names=[CLASS_NAMES[i] for i in class_indices],
        section_or_page=section_or_page,
        chunk_index=chunk_index,
        text=text,
        char_count=len(text),
        word_count=len(text.split()),
        content_sha256=compute_text_sha256(text),
    )


@pytest.fixture
def chroma_work_dir() -> Iterator[Path]:
    """Ordinary temp directory (no symlinks) with Windows handle cleanup safety net."""
    temp_dir = tempfile.TemporaryDirectory(
        prefix="kisanai_retrieval_test_",
        ignore_cleanup_errors=True,
    )
    try:
        yield Path(temp_dir.name)
    finally:
        reset_vector_store()
        reset_embedding_service()
        temp_dir.cleanup()


def test_retrieval_request_validation_and_bounds() -> None:
    """Valid requests pass; empty query, invalid class_index, and bad top_k fail."""
    req = RetrievalRequest(query="  early blight symptoms  ", class_index=1, top_k=5)
    assert req.query == "early blight symptoms"
    assert req.class_index == 1
    assert req.top_k == 5

    with pytest.raises(ValidationError):
        RetrievalRequest(query="   ")

    with pytest.raises(ValidationError):
        RetrievalRequest(query="valid query", class_index=-1)

    with pytest.raises(ValidationError):
        RetrievalRequest(query="valid query", class_index=10)

    with pytest.raises(ValidationError):
        RetrievalRequest(query="valid query", top_k=0)

    with pytest.raises(ValidationError):
        RetrievalRequest(query="valid query", top_k=11)


def test_metadata_flattening_and_unflattening_handles_lists_and_none() -> None:
    """Flattened ChromaDB metadata must contain only scalars and restore None/lists."""
    chunk = _make_chunk(
        source_id="tnau_pdf",
        section_or_page="page 23",
        chunk_index=0,
        text="Early blight causes bull's eye rings on older tomato leaves.",
        class_indices=[1, 2],
        publication_date=None,
    )

    flat = flatten_chunk_metadata(chunk)
    assert all(isinstance(v, (str, int, float, bool)) for v in flat.values())
    assert flat["publication_date"] == ""
    assert flat["class_0"] is False
    assert flat["class_1"] is True
    assert flat["class_2"] is True
    assert flat["class_3"] is False
    assert flat["class_9"] is False
    assert flat["class_indices"] == "1,2"
    assert flat["class_names"] == f"{CLASS_NAMES[1]}|{CLASS_NAMES[2]}"

    restored = unflatten_chunk_metadata(flat)
    assert restored["source_id"] == "tnau_pdf"
    assert restored["source_title"] == "Sample Tomato Advisory"
    assert restored["source_url"] == "https://example.org/tomato"
    assert restored["section_or_page"] == "page 23"
    assert restored["publication_date"] is None
    assert restored["class_indices"] == [1, 2]
    assert restored["class_names"] == [CLASS_NAMES[1], CLASS_NAMES[2]]


def test_deterministic_chunk_ids_and_duplicate_insertion(chroma_work_dir: Path) -> None:
    """Deterministic chunk IDs upsert idempotently without duplicating records."""
    c1 = _make_chunk("src_a", "page 1", 0, "Early blight concentric rings.", [1])
    c1_dup = _make_chunk("src_a", "page 1", 0, "Early blight concentric rings.", [1])
    assert c1.chunk_id == c1_dup.chunk_id

    encoder = _DeterministicFakeEncoder()
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    store = ChromaVectorStore(persist_dir=chroma_work_dir / "db", collection_name="test_kb")
    try:
        embeddings = embedder.embed_documents([c1.text])
        assert encoder.calls[0][0].startswith(DOCUMENT_PREFIX)

        assert store.upsert_chunks([c1], embeddings) == 1
        assert store.count() == 1
        # Re-upserting the exact same deterministic chunk_id must not duplicate
        assert store.upsert_chunks([c1_dup], embeddings) == 1
        assert store.count() == 1

        info = store.inspect_collection()
        assert info["exists"] is True
        assert info["count"] == 1
        assert info["metadata"].get("hnsw:space") == "cosine"
    finally:
        store.close()


def test_cosine_retrieval_class_filtering_topk_and_provenance(chroma_work_dir: Path) -> None:
    """Retrieval must honor cosine ranking, class filters, top_k, and full citations."""
    chunks = [
        _make_chunk("niphm_2014", "page 50", 0, "Early blight concentric rings on tomato.", [1]),
        _make_chunk("tnau_pdf", "page 23", 1, "Late blight Phytophthora water-soaked spots.", [2], publication_date=None),
        _make_chunk("niphm_2014", "page 44", 2, "Red spider mite fine webbing on leaves.", [5]),
    ]
    encoder = _DeterministicFakeEncoder()
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    store = ChromaVectorStore(persist_dir=chroma_work_dir / "db", collection_name="test_kb")
    try:
        store.upsert_chunks(chunks, embedder.embed_documents([c.text for c in chunks]))

        # Unfiltered query for early blight
        result = retrieve_evidence(
            RetrievalRequest(query="early blight symptoms", top_k=2),
            embedding_service=embedder,
            vector_store=store,
            min_similarity=0.5,
        )
        assert encoder.calls[-1][0].startswith(QUERY_PREFIX)
        assert result.evidence_status == "sufficient"
        assert result.result_count == 1  # unrelated orthogonal chunks filtered out
        top = result.results[0]
        assert top.source_id == "niphm_2014"
        assert top.section_or_page == "page 50"
        assert top.source_url == "https://example.org/tomato"
        assert top.similarity_score == pytest.approx(1.0, abs=1e-4)

        # Class filter matching supported class 5 only
        filtered = retrieve_evidence(
            RetrievalRequest(query="spider mite webbing", class_index=5, top_k=5),
            embedding_service=embedder,
            vector_store=store,
            min_similarity=0.5,
        )
        assert filtered.evidence_status == "sufficient"
        assert filtered.result_count == 1
        assert filtered.results[0].source_id == "niphm_2014"
        assert filtered.results[0].section_or_page == "page 44"
        assert filtered.results[0].publication_date == "2014-01"

        # Class 2 (Late Blight) is temporarily unsupported after P0 safety quarantine
        late_blight = retrieve_evidence(
            RetrievalRequest(query="late blight Phytophthora", class_index=2, top_k=5),
            embedding_service=embedder,
            vector_store=store,
            min_similarity=0.5,
        )
        assert late_blight.evidence_status == "insufficient"
        assert late_blight.result_count == 0
        assert late_blight.results == []

        # Class 3 (Leaf Mold) has no local chunks -> honest insufficient evidence
        leaf_mold = retrieve_evidence(
            RetrievalRequest(query="early blight concentric rings", class_index=3, top_k=5),
            embedding_service=embedder,
            vector_store=store,
            min_similarity=0.5,
        )
        assert leaf_mold.evidence_status == "insufficient"
        assert leaf_mold.result_count == 0
        assert leaf_mold.results == []

        # Class 6 (Target Spot) has no local chunks -> honest insufficient evidence
        target_spot = retrieve_evidence(
            RetrievalRequest(query="early blight concentric rings", class_index=6, top_k=5),
            embedding_service=embedder,
            vector_store=store,
            min_similarity=0.5,
        )
        assert target_spot.evidence_status == "insufficient"
        assert target_spot.result_count == 0

        # Similarity threshold drops unrelated query
        low_sim = retrieve_evidence(
            RetrievalRequest(query="completely unrelated topic", top_k=5),
            embedding_service=embedder,
            vector_store=store,
            min_similarity=0.9,
        )
        assert low_sim.evidence_status == "insufficient"
        assert low_sim.result_count == 0
    finally:
        store.close()


def test_empty_collection_and_missing_index_behavior(chroma_work_dir: Path) -> None:
    """Missing/empty ChromaDB index must return empty_index without crashing."""
    embedder = EmbeddingService(encoder=_DeterministicFakeEncoder(), device="cpu")
    store = ChromaVectorStore(persist_dir=chroma_work_dir / "absent_db", collection_name="test_kb")
    try:
        assert store.count() == 0
        result = retrieve_evidence(
            RetrievalRequest(query="tomato leaf curl", class_index=7, top_k=3),
            embedding_service=embedder,
            vector_store=store,
        )
        assert result.evidence_status == "empty_index"
        assert result.result_count == 0
        assert result.results == []
        assert "empty" in result.message.lower()
    finally:
        store.close()


def test_missing_embedding_model_raises_actionable_error(chroma_work_dir: Path) -> None:
    """When no encoder is injected and local model dir is missing, raise EmbeddingModelNotFoundError."""
    missing_dir = chroma_work_dir / "no_model_here"
    embedder = EmbeddingService(model_dir=missing_dir, device="cpu")
    with pytest.raises(EmbeddingModelNotFoundError, match="Local embedding model"):
        embedder.embed_query("early blight")


def test_incorrect_embedding_dimension_rejected() -> None:
    """Vectors whose dimension != 384 must be rejected with EmbeddingDimensionError."""
    bad_encoder = lambda texts: [[0.1, 0.2, 0.3] for _ in texts]
    embedder = EmbeddingService(encoder=bad_encoder, dimension=384, device="cpu")
    with pytest.raises(EmbeddingDimensionError, match="384"):
        embedder.embed_query("early blight")


def test_cosine_distance_to_similarity_helper() -> None:
    """Cosine distance converts cleanly to bounded similarity score."""
    assert cosine_distance_to_similarity(0.0) == 1.0
    assert cosine_distance_to_similarity(0.25) == 0.75
    assert cosine_distance_to_similarity(1.0) == 0.0
    assert cosine_distance_to_similarity(2.5) == -1.0


def test_retrieve_api_contract_and_error_handling(chroma_work_dir: Path) -> None:
    """POST /api/v1/retrieve must follow APIResponse/ErrorResponse contracts cleanly."""
    chunks = [
        _make_chunk("niphm_2014", "page 50", 0, "Early blight concentric rings on foliage.", [1]),
    ]
    encoder = _DeterministicFakeEncoder()
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    store = ChromaVectorStore(persist_dir=chroma_work_dir / "api_db", collection_name="test_kb")
    try:
        store.upsert_chunks(chunks, embedder.embed_documents([c.text for c in chunks]))
        set_embedding_service(embedder)
        set_vector_store(store)

        ok_resp = client.post(
            "/api/v1/retrieve",
            json={"query": "early blight concentric spots", "class_index": 1, "top_k": 3},
        )
        assert ok_resp.status_code == 200
        body = ok_resp.json()
        assert body["status"] == "success"
        data = body["data"]
        assert data["evidence_status"] == "sufficient"
        assert data["result_count"] == 1
        assert data["class_index"] == 1
        assert data["class_name"] == CLASS_NAMES[1]
        assert data["results"][0]["source_id"] == "niphm_2014"
        assert data["results"][0]["section_or_page"] == "page 50"
        assert "not factual confidence" in data["disclaimer"].lower()

        # Invalid class_index -> standardized 422 ErrorResponse
        bad_class = client.post(
            "/api/v1/retrieve",
            json={"query": "early blight", "class_index": 99},
        )
        assert bad_class.status_code == 422
        assert bad_class.json()["status"] == "error"

        # Invalid top_k -> standardized 422 ErrorResponse
        bad_topk = client.post(
            "/api/v1/retrieve",
            json={"query": "early blight", "top_k": 25},
        )
        assert bad_topk.status_code == 422
        assert bad_topk.json()["status"] == "error"

        # Missing embedding model -> 503 ErrorResponse without leaking paths
        set_embedding_service(
            EmbeddingService(model_dir=chroma_work_dir / "missing_weights", device="cpu")
        )
        missing_model_resp = client.post(
            "/api/v1/retrieve",
            json={"query": "early blight", "class_index": 1},
        )
        assert missing_model_resp.status_code == 503
        err_body = missing_model_resp.json()
        assert err_body["status"] == "error"
        assert "missing_weights" not in (err_body.get("detail") or "")
    finally:
        reset_vector_store()
        reset_embedding_service()
        store.close()


def test_reset_collection_clears_stale_records(chroma_work_dir: Path) -> None:
    """Explicit administrative reset_collection() must clear previous entries cleanly."""
    c1 = _make_chunk("src_a", "page 1", 0, "Early blight test chunk.", [1])
    embedder = EmbeddingService(encoder=_DeterministicFakeEncoder(), device="cpu")
    store = ChromaVectorStore(persist_dir=chroma_work_dir / "reset_db", collection_name="test_kb")
    try:
        store.upsert_chunks([c1], embedder.embed_documents([c1.text]))
        assert store.count() == 1
        store.reset_collection()
        assert store.count() == 0
    finally:
        store.close()
