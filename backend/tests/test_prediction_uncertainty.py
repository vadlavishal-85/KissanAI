"""Tests for Phase 4.5 Step 4 prediction uncertainty and conservative abstention.

NOTE: Zero labeled validation/calibration images exist locally under `data/`.
These tests verify mathematical accuracy, numerical stability, invalid-input guards,
and safe abstention routing across /api/v1/predict and /api/v1/analyze.
"""

import io
import math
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
from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES, ModelNotFoundError
from app.schemas.knowledge import KnowledgeChunk
from app.services.embedding_service import (
    EmbeddingService,
    reset_embedding_service,
    set_embedding_service,
)
from app.services.knowledge_base import compute_chunk_id, compute_text_sha256
from app.services.prediction_uncertainty_service import (
    InvalidProbabilityDistributionError,
    compute_entropy,
    evaluate_prediction_uncertainty,
)
from app.services.vector_store import (
    ChromaVectorStore,
    reset_vector_store,
    set_vector_store,
)

client = TestClient(app)


def _textured_png_bytes() -> bytes:
    size = 160
    arr = np.full((size, size, 3), (180, 175, 160), dtype=np.uint8)
    rng = np.random.default_rng(42)
    arr = np.clip(arr.astype(np.int16) + rng.integers(-8, 9, size=arr.shape), 0, 255).astype(np.uint8)
    cv2.ellipse(arr, (size // 2, size // 2), (56, 34), -20, 0, 360, (45, 120, 45), -1)
    cv2.line(arr, (28, 98), (132, 62), (85, 165, 70), 2)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


class _FakeClassifier:
    def __init__(self, probs: List[float], cal_meta: dict | None = None) -> None:
        self.probs = probs
        self.cal_meta = cal_meta or {}

    def predict(self, image: Image.Image, top_k: int = 3) -> dict:
        ranked = sorted(enumerate(self.probs), key=lambda kv: kv[1], reverse=True)[:top_k]
        top_preds = [
            {
                "class_index": idx,
                "class_name": CLASS_NAMES[idx],
                "disease_name": READABLE_DISEASE_NAMES[CLASS_NAMES[idx]],
                "confidence": round(float(score), 6),
            }
            for idx, score in ranked
        ]
        return {
            "prediction": top_preds[0],
            "top_predictions": top_preds,
            "all_probabilities": list(self.probs),
            "calibration_metadata": dict(self.cal_meta),
            "model": {
                "architecture": "EfficientNet-B0",
                "experiment": "Experiment C",
                "input_size": 224,
                "num_classes": 10,
                "device": "cpu",
                "best_epoch": 8,
            },
        }


class _SpyEncoder:
    def __init__(self) -> None:
        self.calls: List[List[str]] = []

    def __call__(self, texts: List[str]) -> List[List[float]]:
        self.calls.append(list(texts))
        v = [0.0] * 384
        v[0] = 1.0
        return [v for _ in texts]


@pytest.fixture
def isolated_rag() -> Iterator[_SpyEncoder]:
    td = tempfile.TemporaryDirectory(prefix="kisanai_unc_test_", ignore_cleanup_errors=True)
    encoder = _SpyEncoder()
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    store = ChromaVectorStore(persist_dir=Path(td.name) / "db", collection_name="test_unc_col")
    text = "Early blight symptoms on tomato leaves."
    chunk = KnowledgeChunk(
        chunk_id=compute_chunk_id("test_src", "page 1", 0),
        source_id="test_src",
        source_title="Test",
        publisher="Test",
        source_url="https://example.org",
        publication_date="2023-01",
        retrieval_date="2026-12-28",
        license="local_test",
        storage_permission="local_only_no_git",
        class_indices=[1],
        class_names=[CLASS_NAMES[1]],
        section_or_page="page 1",
        chunk_index=0,
        text=text,
        char_count=len(text),
        word_count=len(text.split()),
        content_sha256=compute_text_sha256(text),
    )
    store.upsert_chunks([chunk], embedder.embed_documents([chunk.text]))
    encoder.calls.clear()
    set_embedding_service(embedder)
    set_vector_store(store)
    try:
        yield encoder
    finally:
        reset_vector_store()
        reset_embedding_service()
        store.close()
        td.cleanup()


def test_high_score_large_margin_and_low_entropy_accepted_uncalibrated() -> None:
    probs = [0.01, 0.91] + [0.01] * 8
    res = evaluate_prediction_uncertainty(probs, expected_num_classes=10)
    assert res.status == "accepted"
    assert res.is_reliable_for_advisory is True
    assert res.top1_score == pytest.approx(0.91)
    assert res.top2_score == pytest.approx(0.01)
    assert res.margin == pytest.approx(0.90)
    assert res.normalized_entropy < 0.30
    assert res.is_calibrated is False
    assert res.thresholds_validated is False
    assert res.calibration_status == "uncalibrated_no_validation_data"
    assert res.prediction_consistency == "not_available_single_pass"
    assert "not guaranteed" in res.message.lower()


def test_high_score_small_margin_marked_uncertain() -> None:
    probs = [0.45, 0.52] + [0.03 / 8] * 8
    res = evaluate_prediction_uncertainty(probs, expected_num_classes=10)
    assert res.status == "uncertain"
    assert res.is_reliable_for_advisory is False
    assert res.margin == pytest.approx(0.07)
    assert any("margin" in r.lower() for r in res.reasons)


def test_similar_top1_top2_scores_abstained() -> None:
    probs = [0.46, 0.48] + [0.06 / 8] * 8
    res = evaluate_prediction_uncertainty(probs, expected_num_classes=10)
    assert res.status == "abstained"
    assert res.is_reliable_for_advisory is False
    assert res.margin == pytest.approx(0.02)
    assert any("near-tied" in r.lower() for r in res.reasons)


def test_high_entropy_uniform_distribution_abstained() -> None:
    probs = [0.1] * 10
    res = evaluate_prediction_uncertainty(probs, expected_num_classes=10)
    assert res.status == "abstained"
    assert res.is_reliable_for_advisory is False
    assert res.entropy == pytest.approx(math.log(10), rel=1e-5)
    assert res.normalized_entropy == pytest.approx(1.0, rel=1e-5)


def test_numerical_stability_exact_zeros_and_tiny_drift() -> None:
    # Exact zeros must not produce NaN in 0*log(0).
    probs_zero = [0.0, 1.0] + [0.0] * 8
    ent, norm = compute_entropy(probs_zero)
    assert ent == 0.0
    assert norm == 0.0
    res = evaluate_prediction_uncertainty(probs_zero, expected_num_classes=10)
    assert res.status == "accepted"

    # Tiny float sum drift and tiny negative rounding tolerated & renormalized.
    probs_drift = [-1e-8, 0.9001] + [0.0125] * 8
    res_drift = evaluate_prediction_uncertainty(probs_drift, expected_num_classes=10)
    assert res_drift.status == "accepted"
    assert math.isfinite(res_drift.entropy)


@pytest.mark.parametrize(
    "bad_probs",
    [
        [],
        [1.0],
        [0.5, 0.5],  # wrong class count (expected 10)
        [math.nan, 0.5, 0.5] + [0.0] * 7,
        [math.inf, 0.0, 0.0] + [0.0] * 7,
        [-0.2, 1.2] + [0.0] * 8,
        [0.2] * 10,  # sums to 2.0
        [0.0] * 10,  # sums to 0.0
    ],
)
def test_invalid_probability_distributions_rejected(bad_probs: List[float]) -> None:
    with pytest.raises(InvalidProbabilityDistributionError):
        evaluate_prediction_uncertainty(bad_probs, expected_num_classes=10)


def test_endpoints_route_accepted_uncertain_abstained_and_unsupported(isolated_rag) -> None:
    encoder = isolated_rag
    payload = _textured_png_bytes()

    # 1. Accepted supported class (1)
    accepted_probs = [0.01, 0.91] + [0.01] * 8
    with patch("app.services.prediction_service.get_classifier", return_value=_FakeClassifier(accepted_probs)):
        p_ok = client.post("/api/v1/predict", files={"file": ("leaf.png", payload, "image/png")})
        a_ok = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", payload, "image/png")},
            data={"query": "early blight symptoms"},
        )
    assert p_ok.status_code == 200
    assert p_ok.json()["data"]["uncertainty"]["status"] == "accepted"
    assert p_ok.json()["data"]["uncertainty"]["is_calibrated"] is False
    assert a_ok.status_code == 200
    assert a_ok.json()["data"]["analysis_status"] == "evidence_retrieved"
    assert len(encoder.calls) == 1

    encoder.calls.clear()

    # 2. Uncertain prediction -> skips retrieval completely
    uncertain_probs = [0.45, 0.52] + [0.03 / 8] * 8
    with patch("app.services.prediction_service.get_classifier", return_value=_FakeClassifier(uncertain_probs)):
        p_u = client.post("/api/v1/predict", files={"file": ("leaf.png", payload, "image/png")})
        a_u = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", payload, "image/png")},
            data={"query": "early blight symptoms"},
        )
    assert p_u.status_code == 200
    assert p_u.json()["data"]["uncertainty"]["status"] == "uncertain"
    assert a_u.status_code == 200
    assert a_u.json()["data"]["analysis_status"] == "uncertain_prediction"
    assert a_u.json()["data"]["evidence_status"] == "insufficient"
    assert a_u.json()["data"]["retrieval"]["result_count"] == 0
    assert encoder.calls == []

    # 3. Abstained prediction -> skips retrieval completely
    abstain_probs = [0.1] * 10
    with patch("app.services.prediction_service.get_classifier", return_value=_FakeClassifier(abstain_probs)):
        p_a = client.post("/api/v1/predict", files={"file": ("leaf.png", payload, "image/png")})
        a_a = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", payload, "image/png")},
            data={"query": "early blight symptoms"},
        )
    assert p_a.status_code == 200
    assert p_a.json()["data"]["uncertainty"]["status"] == "abstained"
    assert a_a.status_code == 200
    assert a_a.json()["data"]["analysis_status"] == "abstained_prediction"
    assert a_a.json()["data"]["evidence_status"] == "insufficient"
    assert encoder.calls == []

    # 4. High score on unsupported class (2 = Late Blight) STILL abstains as unsupported_class
    unsup_probs = [0.01, 0.01, 0.91] + [0.01] * 7
    with patch("app.services.prediction_service.get_classifier", return_value=_FakeClassifier(unsup_probs)):
        a_un = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", payload, "image/png")},
            data={"query": "late blight symptoms"},
        )
    assert a_un.status_code == 200
    assert a_un.json()["data"]["analysis_status"] == "unsupported_class"
    assert a_un.json()["data"]["evidence_status"] == "insufficient"
    assert a_un.json()["data"]["supported_class"] is False
    assert encoder.calls == []


def test_missing_checkpoint_still_returns_503_and_step2_quality_still_runs() -> None:
    payload = _textured_png_bytes()
    with patch(
        "app.services.prediction_service.get_classifier",
        side_effect=ModelNotFoundError("secret/internal/model.pth"),
    ):
        p = client.post("/api/v1/predict", files={"file": ("leaf.png", payload, "image/png")})
        a = client.post("/api/v1/analyze", files={"file": ("leaf.png", payload, "image/png")})
    assert p.status_code == 503
    assert a.status_code == 503
    assert "secret/internal" not in (p.json().get("detail") or "")

    # Blank solid-green image still rejected by Step 2 quality gate before inference.
    buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(34, 139, 34)).save(buf, format="PNG")
    blank = client.post("/api/v1/predict", files={"file": ("blank.png", buf.getvalue(), "image/png")})
    assert blank.status_code == 422
