"""Tests for Phase 4.5 Step 5 layered multilingual query-intent / OOD detection."""

import io
import math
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

from app.main import app
from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES
from app.schemas.knowledge import KnowledgeChunk
from app.schemas.prediction import ModelMetadata, PredictionClassScore, PredictionData, PredictionUncertainty
from app.schemas.retrieval import RetrievalRequest
from app.services.embedding_service import (
    EmbeddingService,
    reset_embedding_service,
    set_embedding_service,
)
from app.services.knowledge_base import compute_chunk_id, compute_text_sha256
from app.services.prediction_service import CONFIDENCE_DISCLAIMER
from app.services.query_ood_service import (
    ContrastiveQueryIntentGate,
    QueryIntentResult,
    reset_query_intent_gate,
)
from app.services.retrieval_service import RetrievalServiceError, retrieve_evidence
from app.services.vector_store import (
    ChromaVectorStore,
    reset_vector_store,
    set_vector_store,
)

client = TestClient(app)


def _textured_png() -> bytes:
    size = 160
    arr = np.full((size, size, 3), (180, 175, 160), dtype=np.uint8)
    rng = np.random.default_rng(42)
    arr = np.clip(arr.astype(np.int16) + rng.integers(-8, 9, size=arr.shape), 0, 255).astype(np.uint8)
    cv2.ellipse(arr, (size // 2, size // 2), (56, 34), -20, 0, 360, (45, 120, 45), -1)
    cv2.line(arr, (28, 98), (132, 62), (85, 165, 70), 2)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def _basis(axis: int, dim: int = 384) -> List[float]:
    v = [0.0] * dim
    v[axis] = 1.0
    return v


class _SemanticStubEncoder:
    def __call__(self, texts: List[str]) -> List[List[float]]:
        out: List[List[float]] = []
        for t in texts:
            low = t.lower()
            if any(k in low for k in ("tomato", "blight", "टमाटर", "టమాటా")):
                out.append(_basis(0))
            elif any(k in low for k in ("kubernetes", "python", "sql", "code", "programming")):
                out.append(_basis(1))
            elif "ambiguous" in low:
                # Equal projection onto positive (0) and negative (1) anchors -> margin 0.0
                v = [0.0] * 384
                v[0] = 1.0 / math.sqrt(2.0)
                v[1] = 1.0 / math.sqrt(2.0)
                out.append(v)
            else:
                out.append(_basis(2))
        return out


class _StubIntentGate(ContrastiveQueryIntentGate):
    def __init__(self, status: str, score: float = 0.0) -> None:
        super().__init__()
        self._status = status
        self._score = score

    def evaluate(self, query_embedding, embedder) -> QueryIntentResult:
        return QueryIntentResult(
            status=self._status,  # type: ignore[arg-type]
            intent_score=self._score,
            message=f"Stub intent result: {self._status}",
        )


def _fake_prediction(class_index: int = 1, unc_status: str = "accepted") -> PredictionData:
    cls_name = CLASS_NAMES[class_index]
    top = [
        PredictionClassScore(
            class_index=i,
            class_name=CLASS_NAMES[i],
            disease_name=READABLE_DISEASE_NAMES[CLASS_NAMES[i]],
            confidence=0.90 if i == class_index else 0.05,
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
        uncertainty=PredictionUncertainty(
            status=unc_status,  # type: ignore[arg-type]
            is_reliable_for_advisory=(unc_status == "accepted"),
            top1_score=0.90 if unc_status == "accepted" else 0.40,
            top2_score=0.05 if unc_status == "accepted" else 0.35,
            margin=0.85 if unc_status == "accepted" else 0.05,
            entropy=0.40 if unc_status == "accepted" else 1.80,
            normalized_entropy=0.17 if unc_status == "accepted" else 0.78,
            num_classes=10,
            is_calibrated=False,
            thresholds_validated=False,
            calibration_status="uncalibrated_no_validation_data",
            prediction_consistency="not_available_single_pass",
            reasons=[] if unc_status == "accepted" else ["test_uncertain"],
            message="Uncertain test prediction." if unc_status != "accepted" else "Accepted.",
        ),
        disclaimer=CONFIDENCE_DISCLAIMER,
    )


@pytest.fixture
def isolated_ood_env() -> Iterator[tuple[ChromaVectorStore, EmbeddingService]]:
    td = tempfile.TemporaryDirectory(prefix="kisanai_ood_test_", ignore_cleanup_errors=True)
    embedder = EmbeddingService(encoder=_SemanticStubEncoder(), device="cpu")
    store = ChromaVectorStore(persist_dir=Path(td.name) / "db", collection_name="test_ood_col")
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
    set_embedding_service(embedder)
    set_vector_store(store)
    reset_query_intent_gate()
    try:
        yield store, embedder
    finally:
        reset_query_intent_gate()
        reset_vector_store()
        reset_embedding_service()
        store.close()
        td.cleanup()


def test_contrastive_intent_gate_en_hi_te_ood_and_ambiguous() -> None:
    embedder = EmbeddingService(encoder=_SemanticStubEncoder(), device="cpu")
    gate = ContrastiveQueryIntentGate(
        positive_anchors=["tomato disease symptoms", "टमाटर रोग", "టమాటా వ్యాధి"],
        negative_anchors=["kubernetes programming code", "sql database"],
        top_k_anchors=1,
        accept_margin=0.05,
        reject_margin=0.0,
        min_pos_similarity=0.5,
    )
    for q in (
        "tomato early blight spots",
        "टमाटर की पत्तियों पर रोग",
        "టమాటా ఆకులపై మచ్చలు",
    ):
        res = gate.evaluate(embedder.embed_query(q), embedder)
        assert res.status == "in_domain"
        assert res.intent_score is not None and res.intent_score > 0.5

    ood_res = gate.evaluate(embedder.embed_query("kubernetes python debugging"), embedder)
    assert ood_res.status == "out_of_domain"
    assert ood_res.intent_score is not None and ood_res.intent_score < 0.0

    # Equal pos/neg similarity -> sits cleanly inside ambiguous band!
    amb_gate = ContrastiveQueryIntentGate(
        positive_anchors=["tomato disease"],
        negative_anchors=["kubernetes code"],
        top_k_anchors=1,
        accept_margin=0.05,
        reject_margin=-0.05,
        min_pos_similarity=0.5,
    )
    amb_res = amb_gate.evaluate(embedder.embed_query("ambiguous"), embedder)
    assert amb_res.status == "ambiguous"

    # NaN vector safely treated as ambiguous rather than crashing or accepting.
    nan_res = gate.evaluate([math.nan] * 384, embedder)
    assert nan_res.status == "ambiguous"


def test_retrieve_blocks_ood_and_ambiguous_before_vector_search(isolated_ood_env) -> None:
    store, embedder = isolated_ood_env
    with patch.object(store, "query") as mock_query:
        ood = retrieve_evidence(
            RetrievalRequest(query="How do I configure Kubernetes?", class_index=1, top_k=5),
            embedding_service=embedder,
            vector_store=store,
            intent_gate=_StubIntentGate("out_of_domain", -0.05),
        )
        amb = retrieve_evidence(
            RetrievalRequest(query="help me with spots", class_index=1, top_k=5),
            embedding_service=embedder,
            vector_store=store,
            intent_gate=_StubIntentGate("ambiguous", 0.02),
        )
    assert ood.query_intent_status == "out_of_domain"
    assert ood.evidence_status == "insufficient"
    assert ood.relevance_status == "low_relevance"
    assert ood.result_count == 0
    assert amb.query_intent_status == "ambiguous"
    assert amb.evidence_status == "insufficient"
    assert amb.result_count == 0
    mock_query.assert_not_called()


def test_retrieve_in_domain_low_similarity_marks_low_relevance(isolated_ood_env) -> None:
    store, embedder = isolated_ood_env
    res = retrieve_evidence(
        RetrievalRequest(query="unrelated gibberish xyz", class_index=1, top_k=5),
        embedding_service=embedder,
        vector_store=store,
        intent_gate=_StubIntentGate("in_domain", 0.08),
    )
    assert res.query_intent_status == "in_domain"
    assert res.relevance_status == "low_relevance"
    assert res.evidence_status == "insufficient"
    assert res.result_count == 0
    assert "classes 2" not in res.message.lower()


def test_retrieve_in_domain_returns_relevant_evidence(isolated_ood_env) -> None:
    store, embedder = isolated_ood_env
    res = retrieve_evidence(
        RetrievalRequest(query="tomato early blight", class_index=1, top_k=5),
        embedding_service=embedder,
        vector_store=store,
        intent_gate=_StubIntentGate("in_domain", 0.12),
    )
    assert res.query_intent_status == "in_domain"
    assert res.relevance_status == "relevant"
    assert res.evidence_status == "sufficient"
    assert res.result_count == 1


def test_analyze_preserves_order_and_blocks_ood_and_uncertain(isolated_ood_env) -> None:
    store, _ = isolated_ood_env
    payload = _textured_png()

    # Uncertain prediction must NOT trigger retrieval/intent gate.
    with (
        patch("app.services.advisory_service.predict_leaf_disease", return_value=_fake_prediction(1, "uncertain")),
        patch("app.services.advisory_service.retrieve_evidence") as mock_ret,
    ):
        u_resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", payload, "image/png")},
            data={"query": "tomato early blight"},
        )
    assert u_resp.status_code == 200
    assert u_resp.json()["data"]["analysis_status"] == "uncertain_prediction"
    mock_ret.assert_not_called()

    # Accepted prediction + OOD query -> out_of_domain_query, zero evidence chunks.
    from app.services import advisory_service as adv_mod
    real_ret = adv_mod.retrieve_evidence
    with (
        patch("app.services.advisory_service.predict_leaf_disease", return_value=_fake_prediction(1, "accepted")),
        patch(
            "app.services.advisory_service.retrieve_evidence",
            side_effect=lambda request, embedding_service, vector_store: real_ret(
                request=request,
                embedding_service=embedding_service,
                vector_store=vector_store,
                intent_gate=_StubIntentGate("out_of_domain", -0.04),
            ),
        ),
    ):
        ood_resp = client.post(
            "/api/v1/analyze",
            files={"file": ("leaf.png", payload, "image/png")},
            data={"query": "How do I configure Kubernetes ingress?"},
        )
    assert ood_resp.status_code == 200
    assert ood_resp.json()["data"]["analysis_status"] == "out_of_domain_query"
    assert ood_resp.json()["data"]["evidence_status"] == "insufficient"
    assert ood_resp.json()["data"]["retrieval"]["result_count"] == 0


def test_empty_and_invalid_queries_and_missing_collection(isolated_ood_env) -> None:
    empty_resp = client.post("/api/v1/retrieve", json={"query": "   ", "top_k": 5})
    assert empty_resp.status_code == 422

    bad_resp = client.post("/api/v1/retrieve", json={"query": "tomato", "class_index": 99})
    assert bad_resp.status_code == 422

    # Missing collection returns empty_index cleanly.
    with tempfile.TemporaryDirectory(prefix="kisanai_empty_ood_") as td:
        empty_store = ChromaVectorStore(persist_dir=Path(td), collection_name="absent_col")
        _, embedder = isolated_ood_env
        res = retrieve_evidence(
            RetrievalRequest(query="tomato early blight", class_index=1, top_k=5),
            embedding_service=embedder,
            vector_store=empty_store,
            intent_gate=_StubIntentGate("in_domain", 0.10),
        )
        empty_store.close()
    assert res.evidence_status == "empty_index"
    assert res.result_count == 0
