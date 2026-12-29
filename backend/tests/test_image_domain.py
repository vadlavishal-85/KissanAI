"""Unit and integration-interface tests for Phase 4.5 Step 3 tomato-leaf domain gate.

IMPORTANT:
These are **interface/unit tests** using mock domain-probability stubs and synthetic
images only. Zero real tomato or non-tomato images exist in this repository, so NO
real-world accuracy or domain-classifier performance is claimed or measured here.
"""

import io
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Dict, List
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.main import app
from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES
from app.schemas.knowledge import KnowledgeChunk
from app.schemas.prediction import ModelMetadata, PredictionClassScore, PredictionData
from app.services.embedding_service import (
    EmbeddingService,
    reset_embedding_service,
    set_embedding_service,
)
from app.services.image_domain_service import (
    DOMAIN_CLASS_NAMES,
    DomainModelCompatibilityError,
    DomainModelNotFoundError,
    ImageDomainValidationError,
    TomatoLeafDomainClassifier,
    check_tomato_leaf_domain,
    reset_domain_classifier,
    set_domain_classifier,
)
from app.services.knowledge_base import compute_chunk_id, compute_text_sha256
from app.services.prediction_service import CONFIDENCE_DISCLAIMER
from app.services.vector_store import (
    ChromaVectorStore,
    reset_vector_store,
    set_vector_store,
)

client = TestClient(app)


def _textured_image_bytes(color: tuple[int, int, int] = (45, 120, 45)) -> bytes:
    """Create a textured synthetic PNG that passes Step 2 image-quality checks."""
    size = 160
    arr = np.full((size, size, 3), (180, 175, 160), dtype=np.uint8)
    rng = np.random.default_rng(42)
    arr = np.clip(arr.astype(np.int16) + rng.integers(-8, 9, size=arr.shape), 0, 255).astype(np.uint8)
    cv2.ellipse(arr, (size // 2, size // 2), (56, 34), -20, 0, 360, color, -1)
    cv2.line(arr, (28, 98), (132, 62), (85, 165, 70), 2)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def _solid_green_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(34, 139, 34)).save(buf, format="PNG")
    return buf.getvalue()


class _FakeDomainClassifier:
    def __init__(self, tomato_prob: float) -> None:
        self.tomato_prob = tomato_prob
        self.calls = 0

    def predict_probabilities(self, image: Image.Image) -> Dict[str, float]:
        self.calls += 1
        return {
            "tomato_leaf": self.tomato_prob,
            "non_tomato_other": round(1.0 - self.tomato_prob, 6),
        }


def _fake_prediction(class_index: int = 1) -> PredictionData:
    cls_name = CLASS_NAMES[class_index]
    top = [
        PredictionClassScore(
            class_index=i,
            class_name=CLASS_NAMES[i],
            disease_name=READABLE_DISEASE_NAMES[CLASS_NAMES[i]],
            confidence=0.88 if i == class_index else 0.06,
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
def isolated_env() -> Iterator[_SpyEncoder]:
    td = tempfile.TemporaryDirectory(prefix="kisanai_domain_test_", ignore_cleanup_errors=True)
    encoder = _SpyEncoder()
    embedder = EmbeddingService(encoder=encoder, device="cpu")
    store = ChromaVectorStore(persist_dir=Path(td.name) / "db", collection_name="test_dom_col")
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
        reset_domain_classifier()
        reset_vector_store()
        reset_embedding_service()
        store.close()
        td.cleanup()


def test_domain_gate_is_disabled_by_default_and_never_rejects_images() -> None:
    assert settings.IMAGE_DOMAIN_VALIDATION_ENABLED is False
    img = Image.open(io.BytesIO(_textured_image_bytes()))
    res = check_tomato_leaf_domain(img)
    assert res.is_allowed is True
    assert res.status == "disabled_no_validated_model"
    assert res.model_active is False


@pytest.mark.parametrize(
    "label,tomato_prob",
    [
        ("healthy_tomato_leaf", 0.94),
        ("diseased_tomato_leaf", 0.82),
    ],
)
def test_validated_domain_gate_accepts_tomato_leaf_cases(
    isolated_env, label: str, tomato_prob: float
) -> None:
    encoder = isolated_env
    fake_dom = _FakeDomainClassifier(tomato_prob=tomato_prob)
    set_domain_classifier(fake_dom)
    payload = _textured_image_bytes()
    with (
        patch.object(settings, "IMAGE_DOMAIN_VALIDATION_ENABLED", True),
        patch("app.services.advisory_service.predict_leaf_disease", return_value=_fake_prediction(1)),
    ):
        a_resp = client.post(
            "/api/v1/analyze",
            files={"file": (f"{label}.png", payload, "image/png")},
            data={"query": "early blight symptoms"},
        )
    assert a_resp.status_code == 200
    assert a_resp.json()["data"]["evidence_status"] == "sufficient"
    assert fake_dom.calls == 1
    assert len(encoder.calls) == 1


@pytest.mark.parametrize(
    "category,tomato_prob",
    [
        ("other_crop_leaf", 0.12),
        ("other_plant", 0.08),
        ("human_or_animal", 0.03),
        ("building_or_object", 0.05),
        ("unrelated_photo", 0.01),
        ("ambiguous_image", 0.52),
        ("low_confidence_domain", 0.48),
    ],
)
def test_active_domain_gate_rejects_or_abstains_before_inference_and_retrieval(
    isolated_env, category: str, tomato_prob: float
) -> None:
    encoder = isolated_env
    fake_dom = _FakeDomainClassifier(tomato_prob=tomato_prob)
    set_domain_classifier(fake_dom)
    payload = _textured_image_bytes()

    with (
        patch.object(settings, "IMAGE_DOMAIN_VALIDATION_ENABLED", True),
        patch("app.services.prediction_service.get_classifier") as mock_clf,
    ):
        p_resp = client.post(
            "/api/v1/predict",
            files={"file": (f"{category}.png", payload, "image/png")},
        )
    assert p_resp.status_code == 422
    assert p_resp.json()["status"] == "error"
    mock_clf.assert_not_called()

    mock_pred = MagicMock()
    with (
        patch.object(settings, "IMAGE_DOMAIN_VALIDATION_ENABLED", True),
        patch("app.services.advisory_service.predict_leaf_disease", mock_pred),
    ):
        a_resp = client.post(
            "/api/v1/analyze",
            files={"file": (f"{category}.png", payload, "image/png")},
            data={"query": "early blight symptoms"},
        )
    assert a_resp.status_code == 422
    assert a_resp.json()["status"] == "error"
    mock_pred.assert_not_called()
    assert encoder.calls == []
    assert fake_dom.calls == 2


def test_step2_quality_runs_before_domain_gate_and_corrupt_stays_400(isolated_env) -> None:
    fake_dom = _FakeDomainClassifier(tomato_prob=0.99)
    set_domain_classifier(fake_dom)
    with patch.object(settings, "IMAGE_DOMAIN_VALIDATION_ENABLED", True):
        blank_resp = client.post(
            "/api/v1/predict",
            files={"file": ("solid_green.png", _solid_green_bytes(), "image/png")},
        )
        corrupt_resp = client.post(
            "/api/v1/predict",
            files={"file": ("corrupt.png", b"broken-bytes", "image/png")},
        )
    assert blank_resp.status_code == 422
    assert "solid or nearly flat green" in blank_resp.json()["detail"].lower()
    assert corrupt_resp.status_code == 400
    assert fake_dom.calls == 0


def test_missing_domain_model_returns_503_without_leaking_paths_when_enabled() -> None:
    with (
        patch.object(settings, "IMAGE_DOMAIN_VALIDATION_ENABLED", True),
        patch(
            "app.services.image_domain_service.get_domain_classifier",
            side_effect=DomainModelNotFoundError("secret/internal/domain.pth"),
        ),
    ):
        p_resp = client.post(
            "/api/v1/predict",
            files={"file": ("leaf.png", _textured_image_bytes(), "image/png")},
        )
        a_resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", _textured_image_bytes(), "image/png")},
        )
    assert p_resp.status_code == 503
    assert a_resp.status_code == 503
    assert "secret/internal" not in (p_resp.json().get("detail") or "")
    assert "secret/internal" not in (a_resp.json().get("detail") or "")


def test_unvalidated_domain_checkpoint_refused_safely() -> None:
    with tempfile.TemporaryDirectory(prefix="kisanai_unval_dom_") as td:
        ckpt_path = Path(td) / "unvalidated_domain.pth"
        torch.save(
            {
                "architecture": "mobilenet_v3_small",
                "class_names": list(DOMAIN_CLASS_NAMES),
                "input_size": 224,
                "validated_for_production": False,
                "model_state_dict": {},
            },
            ckpt_path,
        )
        with pytest.raises(DomainModelCompatibilityError, match="validated_for_production"):
            TomatoLeafDomainClassifier(checkpoint_path=ckpt_path, device="cpu")
