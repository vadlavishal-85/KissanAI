"""Tests for EfficientNet-B0 (Experiment C) model integration and /api/v1/predict."""

import io
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.main import app
from app.models.efficientnet_classifier import (
    CLASS_NAMES,
    EfficientNetTomatoClassifier,
    ModelNotFoundError,
    get_classifier,
    reset_classifier,
)
from app.services.prediction_service import validate_and_load_image

client = TestClient(app)

EXPECTED_CLASSES = (
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy",
)


def _make_image_bytes(
    size: tuple[int, int] = (256, 256),
    fmt: str = "JPEG",
    mode: str = "RGB",
    color: int | tuple[int, ...] = (60, 140, 60),
    textured: bool = False,
) -> bytes:
    """Create a synthetic in-memory image for unit/API testing (not a real dataset sample)."""
    if textured and mode == "RGB" and isinstance(color, tuple) and len(color) == 3:
        w, h = size
        arr = np.full((h, w, 3), (180, 175, 160), dtype=np.uint8)
        rng = np.random.default_rng(42)
        arr = np.clip(arr.astype(np.int16) + rng.integers(-8, 9, size=arr.shape), 0, 255).astype(np.uint8)
        cv2.ellipse(arr, (w // 2, h // 2), (max(4, int(w * 0.36)), max(4, int(h * 0.22))), -20, 0, 360, color, -1)
        cv2.line(arr, (int(w * 0.18), int(h * 0.62)), (int(w * 0.82), int(h * 0.38)), (85, 165, 70), max(1, w // 85))
        img = Image.fromarray(arr, mode="RGB")
    else:
        img = Image.new(mode, size, color=color)
    buf = io.BytesIO()
    if fmt.upper() == "JPEG" and mode != "RGB":
        img = img.convert("RGB")
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_official_class_mapping_preserved() -> None:
    """Official 10-class Experiment C index mapping must remain exact."""
    assert len(CLASS_NAMES) == 10
    assert CLASS_NAMES == EXPECTED_CLASSES


def test_checkpoint_exists_and_metadata_valid() -> None:
    """Trained Experiment C checkpoint should exist at models/ and match expected metadata."""
    ckpt_path = settings.resolved_model_path()
    assert ckpt_path.is_file(), f"Missing checkpoint at {ckpt_path}"
    assert ckpt_path.stat().st_size > 1_000_000

    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    assert isinstance(ckpt, dict)
    assert "model_state_dict" in ckpt
    assert ckpt.get("architecture") == "efficientnet_b0"
    assert ckpt.get("input_size") == 224
    assert tuple(ckpt.get("class_names", ())) == EXPECTED_CLASSES
    assert ckpt.get("class_to_idx") == {name: idx for idx, name in enumerate(EXPECTED_CLASSES)}
    assert ckpt.get("best_epoch") == 8


def test_cpu_model_loading_output_dim_and_preprocessing() -> None:
    """Classifier must load cleanly on CPU, output 10 logits, and preprocess to (1, 3, 224, 224)."""
    classifier = EfficientNetTomatoClassifier(device="cpu")
    assert classifier.device.type == "cpu"
    assert not classifier.model.training

    rgba_image = Image.new("RGBA", (320, 180), color=(40, 120, 40, 255))
    tensor = classifier.preprocess(rgba_image)
    assert tuple(tensor.shape) == (1, 3, 224, 224)
    assert tensor.dtype == torch.float32

    with torch.inference_mode():
        logits = classifier.model(tensor)
    assert tuple(logits.shape) == (1, 10)


def test_singleton_model_loading() -> None:
    """get_classifier() should load the model once and reuse the same instance."""
    reset_classifier()
    first = get_classifier()
    second = get_classifier()
    assert first is second
    assert first.model is not None


def test_predict_endpoint_valid_image_response_structure() -> None:
    """POST /api/v1/predict should return APIResponse[PredictionData] with valid scores."""
    image_bytes = _make_image_bytes(size=(300, 300), fmt="PNG", mode="RGB", textured=True)
    response = client.post(
        "/api/v1/predict",
        files={"file": ("synthetic_leaf.png", image_bytes, "image/png")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert "prediction completed" in body["message"].lower()

    data = body["data"]
    pred = data["prediction"]
    assert 0 <= pred["class_index"] <= 9
    assert pred["class_name"] == EXPECTED_CLASSES[pred["class_index"]]
    assert isinstance(pred["disease_name"], str) and len(pred["disease_name"]) > 0
    assert 0.0 <= pred["confidence"] <= 1.0

    top_preds = data["top_predictions"]
    assert len(top_preds) == 3
    assert top_preds[0] == pred
    assert top_preds[0]["confidence"] >= top_preds[1]["confidence"] >= top_preds[2]["confidence"]
    assert sum(item["confidence"] for item in top_preds) <= 1.0001

    model_info = data["model"]
    assert model_info["architecture"] == "EfficientNet-B0"
    assert model_info["experiment"] == "Experiment C"
    assert model_info["input_size"] == 224
    assert model_info["num_classes"] == 10
    assert model_info["device"] in ("cuda", "cpu")
    assert model_info["best_epoch"] == 8

    assert "not a calibrated probability" in data["disclaimer"].lower()


def test_predict_endpoint_rejects_invalid_file_type() -> None:
    """Non-image MIME types and extensions should be rejected with HTTP 415."""
    response = client.post(
        "/api/v1/predict",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )

    assert response.status_code == 415
    body = response.json()
    assert body["status"] == "error"
    assert body["status_code"] == 415


def test_predict_endpoint_rejects_corrupted_image() -> None:
    """Corrupted bytes disguised as a JPEG should be rejected with HTTP 400."""
    response = client.post(
        "/api/v1/predict",
        files={"file": ("broken.jpg", b"not-a-real-jpeg-file", "image/jpeg")},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["status"] == "error"
    assert body["status_code"] == 400


def test_predict_endpoint_rejects_empty_upload() -> None:
    """Empty file uploads should be rejected with HTTP 400."""
    response = client.post(
        "/api/v1/predict",
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["status"] == "error"
    assert body["status_code"] == 400


def test_predict_endpoint_rejects_oversized_upload() -> None:
    """Uploads larger than MAX_UPLOAD_SIZE_MB should be rejected with HTTP 413."""
    oversized = b"\x00" * (settings.max_upload_size_bytes + 1)
    response = client.post(
        "/api/v1/predict",
        files={"file": ("huge.jpg", oversized, "image/jpeg")},
    )

    assert response.status_code == 413
    body = response.json()
    assert body["status"] == "error"
    assert body["status_code"] == 413


def test_predict_endpoint_rejects_invalid_dimensions() -> None:
    """Tiny images below MIN_IMAGE_DIMENSION should be rejected with HTTP 400."""
    tiny_bytes = _make_image_bytes(size=(4, 4), fmt="PNG")
    response = client.post(
        "/api/v1/predict",
        files={"file": ("tiny.png", tiny_bytes, "image/png")},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["status"] == "error"
    assert body["status_code"] == 400


def test_validate_and_load_image_converts_grayscale_to_rgb() -> None:
    """Grayscale images should be converted to RGB mode during preprocessing."""
    gray_bytes = _make_image_bytes(size=(64, 64), fmt="PNG", mode="L", color=128)
    image = validate_and_load_image(gray_bytes, filename="gray.png", content_type="image/png")
    assert image.mode == "RGB"
    assert image.size == (64, 64)


def test_predict_endpoint_hides_internal_paths_when_checkpoint_missing() -> None:
    """Missing checkpoint should return HTTP 503 without exposing filesystem paths."""
    image_bytes = _make_image_bytes(size=(128, 128), fmt="JPEG", textured=True)
    with patch(
        "app.services.prediction_service.get_classifier",
        side_effect=ModelNotFoundError("secret/internal/path/model.pth"),
    ):
        response = client.post(
            "/api/v1/predict",
            files={"file": ("leaf.jpg", image_bytes, "image/jpeg")},
        )

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "error"
    assert body["status_code"] == 503
    assert "secret/internal/path" not in body["detail"]
    assert "models" not in body["detail"].lower()


def test_missing_checkpoint_direct_error() -> None:
    """Loading a non-existent path directly should raise ModelNotFoundError."""
    with pytest.raises(ModelNotFoundError):
        EfficientNetTomatoClassifier(checkpoint_path=Path("does_not_exist_model.pth"), device="cpu")
