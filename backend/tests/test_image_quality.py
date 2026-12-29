"""Tests for Phase 4.5 Step 2 pre-inference image-quality validation.

NOTE: Zero real tomato leaf images currently exist under `data/` in this repository.
All images in this module are synthetic control images, and default quality thresholds
are explicitly **provisional**.
"""

import io
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import List
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES
from app.main import app
from app.schemas.knowledge import KnowledgeChunk
from app.schemas.prediction import ModelMetadata, PredictionClassScore, PredictionData
from app.services.embedding_service import (
    EmbeddingService,
    reset_embedding_service,
    set_embedding_service,
)
from app.services.image_quality_service import (
    ImageQualityValidationError,
    assess_image_quality,
    validate_image_quality,
)
from app.services.knowledge_base import compute_chunk_id, compute_text_sha256
from app.services.prediction_service import CONFIDENCE_DISCLAIMER
from app.services.vector_store import (
    ChromaVectorStore,
    reset_vector_store,
    set_vector_store,
)

client = TestClient(app)


def _make_synthetic_leaf_array(
    size: int = 256,
    bg: tuple[int, int, int] = (180, 175, 160),
    leaf_color: tuple[int, int, int] = (45, 120, 45),
    spot_color: tuple[int, int, int] = (95, 65, 35),
) -> np.ndarray:
    """Create a deterministic textured synthetic leaf-like RGB array (not a real dataset sample)."""
    img = np.full((size, size, 3), bg, dtype=np.uint8)
    rng = np.random.default_rng(42)
    noise = rng.integers(-8, 9, size=(size, size, 3), dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    center = (size // 2, size // 2)
    axes = (max(8, int(size * 0.36)), max(5, int(size * 0.22)))
    cv2.ellipse(img, center, axes, -20, 0, 360, leaf_color, -1)
    cv2.ellipse(img, center, axes, -20, 0, 360, (25, 75, 25), max(1, size // 128))
    p1 = (int(size * 0.18), int(size * 0.62))
    p2 = (int(size * 0.82), int(size * 0.38))
    cv2.line(img, p1, p2, (85, 165, 70), max(1, size // 85))
    for t in (0.3, 0.45, 0.6, 0.72):
        bx = int(size * (0.18 + 0.64 * t))
        by = int(size * (0.62 - 0.24 * t))
        d = max(4, size // 10)
        cv2.line(img, (bx, by), (bx - d // 2, by - d), (80, 155, 65), max(1, size // 128))
        cv2.line(img, (bx, by), (bx + d // 2, by + d), (80, 155, 65), max(1, size // 128))
    for dx, dy, r in [(-24, -10, 7), (18, 12, 9), (5, -18, 5), (-8, 22, 6)]:
        sx = center[0] + int(dx * size / 256)
        sy = center[1] + int(dy * size / 256)
        sr = max(2, int(r * size / 256))
        cv2.circle(img, (sx, sy), sr, spot_color, -1)
        cv2.circle(img, (sx, sy), sr + 1, (165, 145, 55), 1)
    return img


def _to_bytes(arr: np.ndarray, fmt: str = "PNG", mode: str = "RGB") -> bytes:
    img = Image.fromarray(arr, mode=mode)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _fake_prediction(class_index: int = 1) -> PredictionData:
    cls_name = CLASS_NAMES[class_index]
    top = [
        PredictionClassScore(
            class_index=i,
            class_name=CLASS_NAMES[i],
            disease_name=READABLE_DISEASE_NAMES[CLASS_NAMES[i]],
            confidence=0.85 if i == class_index else 0.075,
        )
        for i in (class_index, (class_index + 1) % 10, (class_index + 2) % 10)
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


class _SpyEncoder:
    def __init__(self) -> None:
        self.calls: List[List[str]] = []

    def __call__(self, texts: List[str]) -> List[List[float]]:
        self.calls.append(list(texts))
        v = [0.0] * 384
        v[0] = 1.0
        return [v for _ in texts]


@pytest.fixture
def isolated_rag() -> Iterator[tuple[ChromaVectorStore, _SpyEncoder]]:
    td = tempfile.TemporaryDirectory(prefix="kisanai_iq_test_", ignore_cleanup_errors=True)
    encoder = _SpyEncoder()
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    store = ChromaVectorStore(persist_dir=Path(td.name) / "db", collection_name="test_iq_col")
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
        yield store, encoder
    finally:
        reset_vector_store()
        reset_embedding_service()
        store.close()
        td.cleanup()


def test_solid_and_near_uniform_images_rejected() -> None:
    rng = np.random.default_rng(7)
    cases = [
        (np.zeros((256, 256, 3), dtype=np.uint8), "blank_black_image"),
        (np.full((256, 256, 3), 255, dtype=np.uint8), "blank_white_image"),
        (np.full((256, 256, 3), (34, 139, 34), dtype=np.uint8), "blank_green_image"),
        (np.full((256, 256, 3), (60, 140, 60), dtype=np.uint8), "blank_green_image"),
        (np.full((256, 256, 3), 128, dtype=np.uint8), "uniform_image"),
        (
            np.clip(
                np.full((256, 256, 3), (60, 140, 60), dtype=np.int16)
                + rng.integers(-2, 3, size=(256, 256, 3)),
                0,
                255,
            ).astype(np.uint8),
            "blank_green_image",
        ),
    ]
    for arr, expected_code in cases:
        res = assess_image_quality(Image.fromarray(arr, mode="RGB"))
        assert res.is_usable is False
        assert res.failure_code == expected_code
        assert res.reason is not None and "leaf" in res.reason.lower()


def test_blur_and_smooth_gradient_rejected_while_mildly_soft_passes() -> None:
    leaf = _make_synthetic_leaf_array(256)

    # Smooth featureless gradient lacks detail.
    grad = np.tile(np.linspace(60, 110, 256, dtype=np.uint8), (256, 1))
    grad_rgb = np.stack([grad // 2, grad, grad // 2], axis=2)
    grad_res = assess_image_quality(Image.fromarray(grad_rgb, mode="RGB"))
    assert grad_res.is_usable is False
    assert grad_res.failure_code == "blurry_image"

    # Heavily blurred synthetic leaf rejected.
    for sigma in (2.5, 4.0, 6.0):
        blurred = cv2.GaussianBlur(leaf, (0, 0), sigma)
        b_res = assess_image_quality(Image.fromarray(blurred, mode="RGB"))
        assert b_res.is_usable is False
        assert b_res.failure_code == "blurry_image"

    # Mildly soft images remain accepted under provisional conservative threshold.
    for sigma in (1.0, 1.5):
        soft = cv2.GaussianBlur(leaf, (0, 0), sigma)
        s_res = assess_image_quality(Image.fromarray(soft, mode="RGB"))
        assert s_res.is_usable is True


def test_exposure_checks_reject_extremes_and_preserve_shadowed_and_sunlit() -> None:
    leaf = _make_synthetic_leaf_array(256)

    too_dark = np.clip(leaf.astype(np.float32) * 0.10, 0, 255).astype(np.uint8)
    dark_res = assess_image_quality(Image.fromarray(too_dark, mode="RGB"))
    assert dark_res.is_usable is False
    assert dark_res.failure_code == "too_dark_image"

    shadowed = np.clip(leaf.astype(np.float32) * 0.35, 0, 255).astype(np.uint8)
    assert assess_image_quality(Image.fromarray(shadowed, mode="RGB")).is_usable is True

    overexposed = np.clip(leaf.astype(np.float32) + 110, 0, 255).astype(np.uint8)
    bright_res = assess_image_quality(Image.fromarray(overexposed, mode="RGB"))
    assert bright_res.is_usable is False
    assert bright_res.failure_code == "overexposed_image"

    sunlit = np.clip(leaf.astype(np.float32) + 45, 0, 255).astype(np.uint8)
    assert assess_image_quality(Image.fromarray(sunlit, mode="RGB")).is_usable is True


def test_grayscale_and_small_valid_leaf_handling() -> None:
    leaf = _make_synthetic_leaf_array(256)
    gray_leaf = cv2.cvtColor(leaf, cv2.COLOR_RGB2GRAY)
    gray_pil = Image.fromarray(gray_leaf, mode="L")
    res = assess_image_quality(gray_pil, input_mode="L")
    assert res.is_usable is True
    assert res.metrics.is_grayscale_input is True

    # Uniform grayscale image MUST still be rejected.
    blank_gray = Image.fromarray(np.full((128, 128), 128, dtype=np.uint8), mode="L")
    with pytest.raises(ImageQualityValidationError) as exc_info:
        validate_image_quality(blank_gray, input_mode="L")
    assert exc_info.value.failure_code == "uniform_image"

    # Small valid textured leaf (64x64) passes.
    small_leaf = _make_synthetic_leaf_array(64)
    assert assess_image_quality(Image.fromarray(small_leaf, mode="RGB")).is_usable is True


@pytest.mark.parametrize(
    "bad_arr",
    [
        np.zeros((256, 256, 3), dtype=np.uint8),
        np.full((256, 256, 3), 255, dtype=np.uint8),
        np.full((256, 256, 3), (34, 139, 34), dtype=np.uint8),
        cv2.GaussianBlur(_make_synthetic_leaf_array(256), (0, 0), 4.0),
        np.clip(_make_synthetic_leaf_array(256).astype(np.float32) * 0.10, 0, 255).astype(np.uint8),
        np.clip(_make_synthetic_leaf_array(256).astype(np.float32) + 110, 0, 255).astype(np.uint8),
    ],
)
def test_predict_and_analyze_reject_unusable_images_before_inference_and_retrieval(
    isolated_rag, bad_arr: np.ndarray
) -> None:
    _, encoder = isolated_rag
    payload = _to_bytes(bad_arr, fmt="PNG")

    with patch("app.services.prediction_service.get_classifier") as mock_clf:
        p_resp = client.post(
            "/api/v1/predict",
            files={"file": ("bad.png", payload, "image/png")},
        )
    assert p_resp.status_code == 422
    p_body = p_resp.json()
    assert p_body["status"] == "error"
    assert p_body["status_code"] == 422
    assert "Traceback" not in (p_body.get("detail") or "")
    mock_clf.assert_not_called()

    mock_pred = MagicMock()
    with patch("app.services.advisory_service.predict_leaf_disease", mock_pred):
        a_resp = client.post(
            "/api/v1/analyze",
            files={"file": ("bad.png", payload, "image/png")},
            data={"query": "early blight symptoms"},
        )
    assert a_resp.status_code == 422
    a_body = a_resp.json()
    assert a_body["status"] == "error"
    assert a_body["status_code"] == 422
    mock_pred.assert_not_called()
    assert encoder.calls == []


def test_corrupt_and_too_small_images_still_return_400(isolated_rag) -> None:
    _, encoder = isolated_rag
    for fname, raw in [
        ("corrupt.png", b"not-an-image"),
        ("tiny.png", _to_bytes(_make_synthetic_leaf_array(12), fmt="PNG")),
    ]:
        p = client.post("/api/v1/predict", files={"file": (fname, raw, "image/png")})
        a = client.post("/api/v1/analyze", files={"file": (fname, raw, "image/png")})
        assert p.status_code == 400
        assert a.status_code == 400
    assert encoder.calls == []


def test_valid_synthetic_leaf_passes_predict_and_analyze(isolated_rag) -> None:
    _, encoder = isolated_rag
    leaf_bytes = _to_bytes(_make_synthetic_leaf_array(256), fmt="JPEG")

    with patch("app.services.advisory_service.predict_leaf_disease", return_value=_fake_prediction(1)):
        a_resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.jpg", leaf_bytes, "image/jpeg")},
            data={"query": "early blight symptoms"},
        )
    assert a_resp.status_code == 200
    assert a_resp.json()["data"]["evidence_status"] == "sufficient"
    assert len(encoder.calls) == 1

    # Full real /api/v1/predict smoke test on valid textured synthetic leaf
    p_resp = client.post(
        "/api/v1/predict",
        files={"file": ("leaf.jpg", leaf_bytes, "image/jpeg")},
    )
    assert p_resp.status_code == 200
    assert p_resp.json()["data"]["model"]["num_classes"] == 10
