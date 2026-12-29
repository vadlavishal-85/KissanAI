"""Tests for KisanAI's unified POST /api/v1/analyze prediction-to-retrieval endpoint."""

import io
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import List
from unittest.mock import patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.models.efficientnet_classifier import (
    CLASS_NAMES,
    READABLE_DISEASE_NAMES,
)
from app.schemas.knowledge import KnowledgeChunk
from app.schemas.prediction import ModelMetadata, PredictionClassScore, PredictionData
from app.schemas.retrieval import RetrievalRequest
from app.services.advisory_service import build_default_retrieval_query
from app.services.embedding_service import (
    EmbeddingService,
    reset_embedding_service,
    set_embedding_service,
)
from app.services.knowledge_base import compute_chunk_id, compute_text_sha256
from app.services.prediction_service import CONFIDENCE_DISCLAIMER, PredictionServiceError
from app.services.retrieval_service import retrieve_evidence
from app.services.vector_store import (
    ChromaVectorStore,
    VectorStoreError,
    reset_vector_store,
    set_vector_store,
)

client = TestClient(app)


def _png_bytes(color: tuple[int, int, int] = (34, 139, 34)) -> bytes:
    """Create a textured synthetic leaf-like PNG (passes Phase 4.5 Step 2 quality checks)."""
    size = 128
    arr = np.full((size, size, 3), (180, 175, 160), dtype=np.uint8)
    rng = np.random.default_rng(42)
    arr = np.clip(arr.astype(np.int16) + rng.integers(-8, 9, size=arr.shape), 0, 255).astype(np.uint8)
    cv2.ellipse(arr, (size // 2, size // 2), (46, 28), -20, 0, 360, color, -1)
    cv2.line(arr, (23, 79), (105, 49), (85, 165, 70), 2)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def _fake_prediction(class_index: int = 1, confidence: float = 0.87) -> PredictionData:
    cls_name = CLASS_NAMES[class_index]
    second_idx = (class_index + 1) % len(CLASS_NAMES)
    third_idx = (class_index + 2) % len(CLASS_NAMES)
    top = [
        PredictionClassScore(
            class_index=class_index,
            class_name=cls_name,
            disease_name=READABLE_DISEASE_NAMES[cls_name],
            confidence=confidence,
        ),
        PredictionClassScore(
            class_index=second_idx,
            class_name=CLASS_NAMES[second_idx],
            disease_name=READABLE_DISEASE_NAMES[CLASS_NAMES[second_idx]],
            confidence=0.08,
        ),
        PredictionClassScore(
            class_index=third_idx,
            class_name=CLASS_NAMES[third_idx],
            disease_name=READABLE_DISEASE_NAMES[CLASS_NAMES[third_idx]],
            confidence=0.05,
        ),
    ]
    return PredictionData(
        prediction=top[0],
        top_predictions=top,
        model=ModelMetadata(
            architecture="EfficientNet-B0",
            experiment="Experiment C",
            input_size=224,
            num_classes=10,
            device="cpu",
            best_epoch=8,
        ),
        disclaimer=CONFIDENCE_DISCLAIMER,
    )


def _basis(axis: int, dim: int = 384) -> List[float]:
    v = [0.0] * dim
    v[axis] = 1.0
    return v


class _CountingFakeEncoder:
    def __init__(self) -> None:
        self.calls: List[List[str]] = []

    def __call__(self, texts: List[str]) -> List[List[float]]:
        self.calls.append(list(texts))
        out: List[List[float]] = []
        for t in texts:
            low = t.lower()
            if "early blight" in low or "अगेती" in t or "ఎర్లీ బ్లైట్" in t:
                out.append(_basis(0))
            elif "bacterial spot" in low:
                out.append(_basis(1))
            else:
                out.append(_basis(2))
        return out


def _make_chunk(source_id: str, page: str, idx: int, text: str, class_indices: List[int]) -> KnowledgeChunk:
    return KnowledgeChunk(
        chunk_id=compute_chunk_id(source_id, page, idx),
        source_id=source_id,
        source_title="Test Advisory",
        publisher="Test Inst",
        source_url="https://example.org/doc",
        publication_date="2014-01",
        retrieval_date="2026-12-25",
        license="local_test",
        storage_permission="local_only_no_git",
        class_indices=class_indices,
        class_names=[CLASS_NAMES[i] for i in class_indices],
        section_or_page=page,
        chunk_index=idx,
        text=text,
        char_count=len(text),
        word_count=len(text.split()),
        content_sha256=compute_text_sha256(text),
    )


@pytest.fixture
def analyze_env() -> Iterator[tuple[ChromaVectorStore, _CountingFakeEncoder, Path]]:
    temp_dir = tempfile.TemporaryDirectory(
        prefix="kisanai_analyze_test_",
        ignore_cleanup_errors=True,
    )
    root = Path(temp_dir.name)
    encoder = _CountingFakeEncoder()
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    store = ChromaVectorStore(persist_dir=root / "db", collection_name="test_curated")
    chunks = [
        _make_chunk("niphm_2014", "page 50", 0, "Early blight symptoms on tomato leaves.", [1]),
        _make_chunk("niphm_2014", "page 51", 1, "Bacterial spot lesions on tomato fruits.", [0]),
    ]
    store.upsert_chunks(chunks, embedder.embed_documents([c.text for c in chunks]))
    encoder.calls.clear()
    set_embedding_service(embedder)
    set_vector_store(store)
    try:
        yield store, encoder, root
    finally:
        reset_vector_store()
        reset_embedding_service()
        store.close()
        temp_dir.cleanup()


def test_analyze_supported_class_default_query_and_preserves_prediction(analyze_env) -> None:
    _, encoder, _ = analyze_env
    pred = _fake_prediction(class_index=1, confidence=0.91)
    with patch("app.services.advisory_service.predict_leaf_disease", return_value=pred):
        resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "success"
    data = body["data"]
    assert data["supported_class"] is True
    assert data["analysis_status"] == "evidence_retrieved"
    assert data["evidence_status"] == "sufficient"
    assert data["query_source"] == "default_template"
    assert data["query_used"] == build_default_retrieval_query("Early Blight")
    assert data["prediction"]["prediction"]["class_index"] == 1
    assert len(data["prediction"]["top_predictions"]) == 3
    assert data["prediction"]["model"]["architecture"] == "EfficientNet-B0"
    assert "not a calibrated probability" in data["prediction"]["disclaimer"].lower()
    assert "out-of-domain" in data["disclaimer"].lower()
    assert data["retrieval"]["class_index"] == 1
    assert data["retrieval"]["result_count"] == 1
    assert data["retrieval"]["results"][0]["source_id"] == "niphm_2014"
    assert data["retrieval"]["results"][0]["section_or_page"] == "page 50"
    assert len(encoder.calls) == 1


@pytest.mark.parametrize(
    "lang_query",
    [
        "What are the symptoms of early blight?",
        "टमाटर में अगेती झुलसा रोग के लक्षण क्या हैं?",
        "టమాటాలో ఎర్లీ బ్లైట్ వ్యాధి లక్షణాలు ఏమిటి?",
    ],
)
def test_analyze_multilingual_queries(analyze_env, lang_query: str) -> None:
    pred = _fake_prediction(class_index=1)
    with patch("app.services.advisory_service.predict_leaf_disease", return_value=pred):
        resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
            data={"query": lang_query, "top_k": "3"},
        )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["query_source"] == "user"
    assert data["query_used"] == lang_query
    assert data["evidence_status"] == "sufficient"
    assert data["retrieval"]["class_index"] == 1


@pytest.mark.parametrize("unsupported_cls", [2, 3, 6, 9])
def test_analyze_unsupported_classes_skip_embedding_and_abstain(analyze_env, unsupported_cls: int) -> None:
    _, encoder, _ = analyze_env
    pred = _fake_prediction(class_index=unsupported_cls, confidence=0.77)
    with patch("app.services.advisory_service.predict_leaf_disease", return_value=pred):
        resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
            data={"query": "early blight symptoms"},
        )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["supported_class"] is False
    assert data["analysis_status"] == "unsupported_class"
    assert data["evidence_status"] == "insufficient"
    assert data["retrieval"]["result_count"] == 0
    assert data["retrieval"]["results"] == []
    assert data["prediction"]["prediction"]["class_index"] == unsupported_cls
    assert len(data["prediction"]["top_predictions"]) == 3
    assert "does not confirm that the plant is healthy" in data["message"].lower()
    # Embedding MUST be skipped completely.
    assert encoder.calls == []


def test_retrieve_service_upfront_gate_skips_embedding_for_unsupported(analyze_env) -> None:
    store, encoder, _ = analyze_env
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    res = retrieve_evidence(
        RetrievalRequest(query="early blight symptoms", class_index=9, top_k=5),
        embedding_service=embedder,
        vector_store=store,
    )
    assert res.evidence_status == "insufficient"
    assert res.result_count == 0
    assert encoder.calls == []


def test_analyze_ignores_client_class_index_override(analyze_env) -> None:
    """Client passing extra form field class_index=0 cannot override model prediction 1."""
    pred = _fake_prediction(class_index=1)
    with patch("app.services.advisory_service.predict_leaf_disease", return_value=pred):
        resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
            data={"query": "bacterial spot lesions", "class_index": "0"},
        )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["prediction"]["prediction"]["class_index"] == 1
    assert data["retrieval"]["class_index"] == 1


def test_analyze_supported_class_with_insufficient_retrieval(analyze_env) -> None:
    """When similarity is below threshold on a supported class, return insufficient_evidence."""
    pred = _fake_prediction(class_index=1)
    with patch("app.services.advisory_service.predict_leaf_disease", return_value=pred):
        resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
            data={"query": "completely unrelated query text"},
        )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["supported_class"] is True
    assert data["analysis_status"] == "insufficient_evidence"
    assert data["evidence_status"] == "insufficient"
    assert data["retrieval"]["result_count"] == 0


def test_analyze_invalid_and_corrupted_images(analyze_env) -> None:
    corrupt = client.post(
        "/api/v1/analyze",
        files={"file": ("broken.png", b"not-a-real-png", "image/png")},
    )
    assert corrupt.status_code == 400
    assert corrupt.json()["status"] == "error"

    bad_type = client.post(
        "/api/v1/analyze",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_type.status_code == 415
    assert bad_type.json()["status"] == "error"


def test_analyze_missing_checkpoint_and_retrieval_errors(analyze_env) -> None:
    _, _, root = analyze_env
    with patch(
        "app.services.advisory_service.predict_leaf_disease",
        side_effect=PredictionServiceError(
            "Disease classification model is currently unavailable.",
            status_code=503,
        ),
    ):
        resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
        )
    assert resp.status_code == 503
    assert resp.json()["status"] == "error"

    # Missing embedding model error propagates cleanly as 503 without leaking paths.
    set_embedding_service(EmbeddingService(model_dir=root / "absent_emb", device="cpu"))
    with patch(
        "app.services.advisory_service.predict_leaf_disease",
        return_value=_fake_prediction(class_index=1),
    ):
        emb_err = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
        )
    assert emb_err.status_code == 503
    assert "absent_emb" not in (emb_err.json().get("detail") or "")

    # VectorStoreError propagates cleanly as 503.
    with (
        patch("app.services.advisory_service.predict_leaf_disease", return_value=_fake_prediction(1)),
        patch.object(ChromaVectorStore, "count", side_effect=VectorStoreError("boom")),
    ):
        vs_err = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
        )
    assert vs_err.status_code == 503


def test_analyze_whitespace_query_and_topk_validation(analyze_env) -> None:
    pred = _fake_prediction(class_index=1)
    with patch("app.services.advisory_service.predict_leaf_disease", return_value=pred):
        ws = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
            data={"query": "    "},
        )
    assert ws.status_code == 200
    assert ws.json()["data"]["query_source"] == "default_template"

    bad_k_low = client.post(
        "/api/v1/analyze",
        files={"file": ("leaf.png", _png_bytes(), "image/png")},
        data={"top_k": "0"},
    )
    assert bad_k_low.status_code == 422

    bad_k_high = client.post(
        "/api/v1/analyze",
        files={"file": ("leaf.png", _png_bytes(), "image/png")},
        data={"top_k": "11"},
    )
    assert bad_k_high.status_code == 422


def test_existing_predict_and_retrieve_remain_compatible(analyze_env) -> None:
    with patch("app.api.predict.predict_leaf_disease", return_value=_fake_prediction(1)):
        p_resp = client.post(
            "/api/v1/predict",
            files={"file": ("leaf.png", _png_bytes(), "image/png")},
        )
    assert p_resp.status_code == 200
    assert p_resp.json()["data"]["prediction"]["class_index"] == 1

    r_resp = client.post(
        "/api/v1/retrieve",
        json={"query": "early blight symptoms", "class_index": 1, "top_k": 3},
    )
    assert r_resp.status_code == 200
    assert r_resp.json()["data"]["evidence_status"] == "sufficient"
