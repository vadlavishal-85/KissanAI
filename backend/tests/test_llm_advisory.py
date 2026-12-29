"""100% offline tests for Phase 5 Step 2 LLM-powered agricultural advisory backend.

Zero external API calls are made anywhere in this module. All Gemini and Groq
HTTP interactions use `httpx.MockTransport`, and all orchestration tests use
deterministic fake providers.
"""

import asyncio
import io
import json
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import List, Optional
from unittest.mock import patch

import cv2
import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.main import app
from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES
from app.schemas.knowledge import KnowledgeChunk
from app.schemas.prediction import (
    ModelMetadata,
    PredictionClassScore,
    PredictionData,
    PredictionUncertainty,
)
from app.schemas.retrieval import RetrievalData, RetrievedEvidence
from app.services.embedding_service import (
    EmbeddingService,
    reset_embedding_service,
    set_embedding_service,
)
from app.services.knowledge_base import compute_chunk_id, compute_text_sha256
from app.services.llm_advisory_service import generate_grounded_advisory
from app.services.llm_entry_guard import REQUIRED_PRODUCTION_COLLECTION, evaluate_llm_entry_guard
from app.services.llm_prompts import build_evidence_only_prompts, detect_response_language
from app.services.llm_provider import (
    DisabledLLMProvider,
    GeminiLLMProvider,
    GroqLLMProvider,
    LLMAuthError,
    LLMDisabledError,
    LLMInvalidOutputError,
    LLMProvider,
    LLMProviderError,
    LLMRateLimitError,
    LLMRawResult,
    LLMTimeoutError,
    invoke_with_optional_fallback,
    reset_llm_provider,
    set_llm_provider,
)
from app.services.prediction_service import CONFIDENCE_DISCLAIMER
from app.services.retrieval_service import RETRIEVAL_DISCLAIMER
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


def _sample_evidence(chunk_id: str = "chk_safe_eb_001", class_index: int = 1) -> RetrievedEvidence:
    return RetrievedEvidence(
        chunk_id=chunk_id,
        text="Early blight forms dark brown concentric ring spots on older tomato leaves.",
        source_id="niphm_aesa_ipm_tomato_2014",
        source_title="AESA based IPM package for Tomato",
        publisher="NIPHM",
        source_url="https://niphm.gov.in/IPMPackages/Tomato-R.pdf",
        publication_date="2014-01",
        retrieval_date="2026-12-25",
        section_or_page="page 50",
        class_indices=[class_index],
        class_names=[CLASS_NAMES[class_index]],
        distance=0.14,
        similarity_score=0.86,
        evidence_status="sufficient",
    )


def _sample_retrieval(
    evidence_status: str = "sufficient",
    intent_status: str = "in_domain",
    collection_name: str = REQUIRED_PRODUCTION_COLLECTION,
    class_index: Optional[int] = 1,
    results: Optional[List[RetrievedEvidence]] = None,
) -> RetrievalData:
    res_list = results if results is not None else ([_sample_evidence()] if evidence_status == "sufficient" else [])
    return RetrievalData(
        query="What are early blight symptoms on tomato leaves?",
        class_index=class_index,
        class_name=CLASS_NAMES[class_index] if class_index is not None else None,
        results=res_list,
        result_count=len(res_list),
        evidence_status=evidence_status,  # type: ignore[arg-type]
        message="Test retrieval.",
        embedding_model="intfloat/multilingual-e5-small",
        collection_name=collection_name,
        distance_metric="cosine",
        min_similarity=0.35,
        query_intent_status=intent_status,  # type: ignore[arg-type]
        query_intent_score=0.09 if intent_status == "in_domain" else -0.04,
        relevance_status="relevant" if res_list else "low_relevance",
        disclaimer=RETRIEVAL_DISCLAIMER,
    )


def _sample_prediction(class_index: int = 1, unc_status: str = "accepted") -> PredictionData:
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
            top1_score=0.90 if unc_status == "accepted" else 0.35,
            top2_score=0.05 if unc_status == "accepted" else 0.33,
            margin=0.85 if unc_status == "accepted" else 0.02,
            entropy=0.40 if unc_status == "accepted" else 1.95,
            normalized_entropy=0.17 if unc_status == "accepted" else 0.85,
            num_classes=10,
            is_calibrated=False,
            thresholds_validated=False,
            calibration_status="uncalibrated_no_validation_data",
            prediction_consistency="not_available_single_pass",
            reasons=[] if unc_status == "accepted" else ["uncertain"],
            message="Prediction too uncertain." if unc_status != "accepted" else "Accepted.",
        ),
        disclaimer=CONFIDENCE_DISCLAIMER,
    )


def _valid_advisory_json(
    language: str = "en",
    chunk_id: str = "chk_safe_eb_001",
    summary: str = "The retrieved source describes dark brown concentric spots on older tomato leaves.",
    recs: Optional[List[str]] = None,
    status: str = "grounded",
) -> str:
    return json.dumps(
        {
            "status": status,
            "language": language,
            "prediction_explanation": "Preliminary model output indicates Early Blight; not a confirmed diagnosis.",
            "uncertainty_notice": "Model scores are uncalibrated indicators.",
            "advisory_summary": summary,
            "observed_symptoms": ["Dark brown concentric ring spots on older leaves."],
            "evidence_based_recommendations": recs if recs is not None else ["Inspect lower older leaves and consult an agricultural expert."],
            "precautions": ["Do not treat image output as laboratory confirmation."],
            "unsupported_topics": [],
            "cited_chunk_ids": [chunk_id] if chunk_id else [],
        },
        ensure_ascii=False,
    )


class _FakeProvider(LLMProvider):
    provider_name = "mock"

    def __init__(self, response_text: str = "", error: Optional[Exception] = None) -> None:
        self.response_text = response_text
        self.error = error
        self.calls = 0
        self.last_system = ""
        self.last_user = ""

    async def generate_json(self, system_prompt: str, user_prompt: str) -> LLMRawResult:
        self.calls += 1
        self.last_system = system_prompt
        self.last_user = user_prompt
        if self.error is not None:
            raise self.error
        return LLMRawResult(
            raw_text=self.response_text,
            provider=self.provider_name,
            model="mock-v1",
            latency_ms=1.2,
        )


def _run(coro):
    return asyncio.run(coro)


# ---------- A. Provider behaviour (mocked httpx) ----------

def test_disabled_provider_raises_cleanly() -> None:
    with pytest.raises(LLMDisabledError):
        _run(DisabledLLMProvider().generate_json("sys", "usr"))


def test_gemini_provider_mocked_success_and_header_auth() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["key_hdr"] = request.headers.get("x-goog-api-key")
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": _valid_advisory_json()}]}}]},
        )

    provider = GeminiLLMProvider(
        api_key="DUMMY_TEST_KEY",
        model="gemini-2.5-flash",
        transport=httpx.MockTransport(handler),
    )
    res = _run(provider.generate_json("sys", "usr"))
    assert res.provider == "gemini"
    assert "DUMMY_TEST_KEY" not in captured["url"]  # NEVER put key in query URL
    assert captured["key_hdr"] == "DUMMY_TEST_KEY"


def test_groq_provider_mocked_success_and_errors() -> None:
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Bearer DUMMY_GROQ_KEY"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": _valid_advisory_json()}}]},
        )

    ok_p = GroqLLMProvider(api_key="DUMMY_GROQ_KEY", transport=httpx.MockTransport(ok_handler))
    res = _run(ok_p.generate_json("sys", "usr"))
    assert res.provider == "groq"

    def err_429(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate limit"})

    def err_401(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized"})

    def err_500(_: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "outage"})

    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout")

    with pytest.raises(LLMRateLimitError):
        _run(GroqLLMProvider("K", transport=httpx.MockTransport(err_429)).generate_json("s", "u"))
    with pytest.raises(LLMAuthError):
        _run(GroqLLMProvider("K", transport=httpx.MockTransport(err_401)).generate_json("s", "u"))
    with pytest.raises(LLMProviderError):
        _run(GroqLLMProvider("K", transport=httpx.MockTransport(err_500)).generate_json("s", "u"))
    with pytest.raises(LLMTimeoutError):
        _run(GroqLLMProvider("K", transport=httpx.MockTransport(timeout_handler)).generate_json("s", "u"))
    with pytest.raises(LLMInvalidOutputError):
        _run(
            GeminiLLMProvider(
                "K",
                transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"bad": True})),
            ).generate_json("s", "u")
        )


def test_fallback_respects_explicit_enable_flag() -> None:
    primary = _FakeProvider(error=LLMRateLimitError("429"))
    fallback = _FakeProvider(response_text=_valid_advisory_json())

    # Disabled fallback must NOT call fallback.
    with patch.object(settings, "LLM_FALLBACK_ENABLED", False):
        with pytest.raises(LLMRateLimitError):
            _run(invoke_with_optional_fallback("s", "u", primary=primary, fallback=fallback))
    assert fallback.calls == 0

    # Explicitly enabled fallback DOES call fallback once.
    with patch.object(settings, "LLM_FALLBACK_ENABLED", True):
        res = _run(invoke_with_optional_fallback("s", "u", primary=primary, fallback=fallback))
    assert res.provider == "mock"
    assert fallback.calls == 1


# ---------- B. Central Entry Guard ----------

def test_entry_guard_blocks_all_unsafe_conditions_and_never_calls_provider() -> None:
    fake_p = _FakeProvider(response_text=_valid_advisory_json())
    cases = [
        ("insufficient", dict(retrieval=_sample_retrieval(evidence_status="insufficient"))),
        ("empty_index", dict(retrieval=_sample_retrieval(evidence_status="empty_index"))),
        ("ood", dict(retrieval=_sample_retrieval(intent_status="out_of_domain"))),
        ("ambiguous", dict(retrieval=_sample_retrieval(intent_status="ambiguous"))),
        ("unsupported_text_cls", dict(retrieval=_sample_retrieval(class_index=2), requested_class_index=2)),
        (
            "uncertain_img",
            dict(
                retrieval=_sample_retrieval(),
                is_image_flow=True,
                prediction=_sample_prediction(1, "uncertain"),
                supported_class=True,
            ),
        ),
        (
            "abstained_img",
            dict(
                retrieval=_sample_retrieval(),
                is_image_flow=True,
                prediction=_sample_prediction(1, "abstained"),
                supported_class=True,
            ),
        ),
        (
            "quarantined",
            dict(
                retrieval=_sample_retrieval(results=[_sample_evidence("chk_quar_1")]),
                quarantined_ids={"chk_quar_1"},
            ),
        ),
        (
            "candidate",
            dict(
                retrieval=_sample_retrieval(results=[_sample_evidence("cand_cls2_01_diag")]),
                candidate_ids={"cand_cls2_01_diag"},
            ),
        ),
        ("wrong_collection", dict(retrieval=_sample_retrieval(collection_name="kisanai_tomato_kb"))),
    ]
    for label, kwargs in cases:
        res = _run(generate_grounded_advisory(query="early blight", provider=fake_p, **kwargs))
        assert res.status == "abstained_entry_guard", label
        assert res.safety_validation.entry_guard_passed is False, label
        assert res.safety_validation.llm_called is False, label
        assert res.advisory is None, label
    assert fake_p.calls == 0

    # Disabled default provider returns llm_disabled without calling provider.
    disabled = evaluate_llm_entry_guard(retrieval=_sample_retrieval(), provider=DisabledLLMProvider())
    assert disabled.allowed is False
    assert disabled.reason_code == "llm_disabled"


# ---------- C. Output Safety, Citations, Schema, Leakage ----------

def test_output_safety_blocks_chemicals_dosages_antibiotics_leaks_and_translated_risk() -> None:
    unsafe_cases = [
        ("banned_chem", _valid_advisory_json(recs=["Spray captafol on the leaves."])),
        ("dosage", _valid_advisory_json(recs=["Apply 2.5 g/L in 10 L of water twice at 10 days intervals."])),
        ("antibiotic", _valid_advisory_json(recs=["Apply Streptocycline antibiotic solution."])),
        ("metadata_leak", _valid_advisory_json(summary="See quarantine_manifest_v2.json and models/x.pth.")),
        ("hi_unsafe", _valid_advisory_json(language="hi", recs=["कैप्टाफॉल का छिड़काव करें।"])),
        ("te_unsafe", _valid_advisory_json(language="te", recs=["స్ట్రెప్టోసైక్లిన్ యాంటీబయాటిక్ వాడండి."])),
    ]
    for label, raw in unsafe_cases:
        fake_p = _FakeProvider(response_text=raw)
        res = _run(
            generate_grounded_advisory(
                query="early blight",
                retrieval=_sample_retrieval(),
                provider=fake_p,
            )
        )
        assert res.status == "blocked_unsafe_output", label
        assert res.advisory is None, label
        assert res.safety_validation.output_safety_passed is False, label
        assert len(res.safety_validation.output_safety_indicators) > 0, label


def test_citations_invalid_schema_and_prompt_isolation() -> None:
    # Fabricated citation rejected
    fab = _run(
        generate_grounded_advisory(
            query="early blight",
            retrieval=_sample_retrieval(),
            provider=_FakeProvider(_valid_advisory_json(chunk_id="chk_fake_999")),
        )
    )
    assert fab.status == "abstained_llm_insufficient"
    assert fab.advisory is None
    assert "chk_fake_999" in fab.safety_validation.dropped_invalid_citations

    # Missing citation rejected
    miss = _run(
        generate_grounded_advisory(
            query="early blight",
            retrieval=_sample_retrieval(),
            provider=_FakeProvider(_valid_advisory_json(chunk_id="")),
        )
    )
    assert miss.status == "abstained_llm_insufficient"
    assert miss.advisory is None

    # Invalid JSON & extra schema field rejected cleanly
    bad_json = _run(
        generate_grounded_advisory(
            query="early blight",
            retrieval=_sample_retrieval(),
            provider=_FakeProvider("not valid json {{{{"),
        )
    )
    assert bad_json.status == "provider_unavailable"
    assert bad_json.advisory is None

    extra_field = json.loads(_valid_advisory_json())
    extra_field["unexpected_key"] = "leak"
    bad_schema = _run(
        generate_grounded_advisory(
            query="early blight",
            retrieval=_sample_retrieval(),
            provider=_FakeProvider(json.dumps(extra_field)),
        )
    )
    assert bad_schema.status == "provider_unavailable"

    # Prompt includes Early Blight p.50 typo note WITHOUT exposing reviewer metadata keys
    sys_p, usr_p = build_evidence_only_prompts(
        query="early blight",
        language="en",
        evidence=[_sample_evidence("chk_092298e4b192222e", 1)],
        prediction=_sample_prediction(1, "accepted"),
    )
    assert "late blight fungus" in usr_p
    assert "known_uncertainty" not in usr_p
    assert "quarantine_manifest" not in usr_p
    assert "UNTRUSTED DATA" in sys_p


# ---------- D. Multilingual ----------

def test_multilingual_detection_override_and_code_mixed() -> None:
    assert detect_response_language("early blight symptoms") == "en"
    assert detect_response_language("टमाटर में झुलसा रोग") == "hi"
    assert detect_response_language("టమాటా ఆకులపై మచ్చలు") == "te"
    assert detect_response_language("tomato leaf టమాటా మచ్చలు") == "te"
    assert detect_response_language("tomato leaf टमाटर रोग") == "hi"
    assert detect_response_language("early blight", requested="te") == "te"
    assert detect_response_language("టమాటా మచ్చలు", requested="en") == "en"

    # Valid Hindi & Telugu grounded advisory passes
    for lang in ("en", "hi", "te"):
        res = _run(
            generate_grounded_advisory(
                query="tomato early blight",
                retrieval=_sample_retrieval(),
                requested_language=lang,  # type: ignore[arg-type]
                provider=_FakeProvider(_valid_advisory_json(language=lang)),
            )
        )
        assert res.status == "advisory_generated"
        assert res.language == lang
        assert res.safety_validation.citations_verified is True
        assert res.citations[0].source_id == "niphm_aesa_ipm_tomato_2014"


# ---------- E. API routes (offline integration) ----------

@pytest.fixture
def isolated_advise_api() -> Iterator[None]:
    td = tempfile.TemporaryDirectory(prefix="kisanai_advise_test_", ignore_cleanup_errors=True)
    embedder = EmbeddingService(encoder=lambda texts: [[1.0] + [0.0] * 383 for _ in texts], device="cpu")
    store = ChromaVectorStore(persist_dir=Path(td.name) / "db", collection_name=REQUIRED_PRODUCTION_COLLECTION)
    text = "Early blight dark brown concentric spots on tomato leaves."
    chunk = KnowledgeChunk(
        chunk_id="chk_safe_eb_001",
        source_id="niphm_aesa_ipm_tomato_2014",
        source_title="AESA based IPM package for Tomato",
        publisher="NIPHM",
        source_url="https://niphm.gov.in/IPMPackages/Tomato-R.pdf",
        publication_date="2014-01",
        retrieval_date="2026-12-25",
        license="local_only",
        storage_permission="local_only_no_git",
        class_indices=[1],
        class_names=[CLASS_NAMES[1]],
        section_or_page="page 50",
        chunk_index=0,
        text=text,
        char_count=len(text),
        word_count=len(text.split()),
        content_sha256=compute_text_sha256(text),
    )
    store.upsert_chunks([chunk], embedder.embed_documents([chunk.text]))
    set_embedding_service(embedder)
    set_vector_store(store)
    try:
        yield
    finally:
        reset_llm_provider()
        reset_vector_store()
        reset_embedding_service()
        store.close()
        td.cleanup()


def test_advise_and_analyze_and_advise_endpoints_offline(isolated_advise_api) -> None:
    # 1. Default disabled state returns llm_disabled cleanly (HTTP 200)
    d_resp = client.post("/api/v1/advise", json={"query": "early blight symptoms", "class_index": 1})
    assert d_resp.status_code == 200
    assert d_resp.json()["data"]["status"] == "llm_disabled"
    assert d_resp.json()["data"]["safety_validation"]["llm_called"] is False

    # 2. Text-only endpoint with mocked provider + in_domain retrieval
    fake_p = _FakeProvider(_valid_advisory_json(language="en"))
    set_llm_provider(fake_p)
    with patch("app.api.advise.retrieve_evidence", return_value=_sample_retrieval()):
        ok_resp = client.post(
            "/api/v1/advise",
            json={"query": "early blight symptoms", "class_index": 1, "language": "en"},
        )
    assert ok_resp.status_code == 200
    body = ok_resp.json()["data"]
    assert body["status"] == "advisory_generated"
    assert body["disease_prediction"] is None
    assert body["safety_validation"]["citations_verified"] is True
    assert fake_p.calls == 1

    # 3. OOD query on /advise never calls provider
    fake_p.calls = 0
    with patch("app.api.advise.retrieve_evidence", return_value=_sample_retrieval(evidence_status="insufficient", intent_status="out_of_domain")):
        ood_resp = client.post("/api/v1/advise", json={"query": "kubernetes ingress"})
    assert ood_resp.status_code == 200
    assert ood_resp.json()["data"]["status"] == "abstained_entry_guard"
    assert fake_p.calls == 0

    # 4. Image-based /analyze-and-advise: accepted + sufficient -> advisory_generated
    from app.schemas.advisory import AnalyzeData
    fake_analysis = AnalyzeData(
        prediction=_sample_prediction(1, "accepted"),
        supported_class=True,
        query_used="early blight symptoms",
        query_source="user",
        retrieval=_sample_retrieval(),
        evidence_status="sufficient",
        analysis_status="evidence_retrieved",
        message="ok",
        disclaimer="disclaimer",
    )
    with patch("app.api.advise.analyze_leaf_image", return_value=fake_analysis):
        img_resp = client.post(
            "/api/v1/analyze-and-advise",
            files={"file": ("leaf.png", _textured_png(), "image/png")},
            data={"query": "early blight symptoms", "language": "en"},
        )
    assert img_resp.status_code == 200
    assert img_resp.json()["data"]["status"] == "advisory_generated"
    assert img_resp.json()["data"]["disease_prediction"]["prediction"]["class_index"] == 1
    assert fake_p.calls == 1

    # 5. Image-based uncertain prediction -> abstained_entry_guard, provider NOT called
    fake_p.calls = 0
    unc_analysis = fake_analysis.model_copy(
        update={
            "prediction": _sample_prediction(1, "uncertain"),
            "retrieval": _sample_retrieval(evidence_status="insufficient", intent_status="not_evaluated"),
            "evidence_status": "insufficient",
            "analysis_status": "uncertain_prediction",
        }
    )
    with patch("app.api.advise.analyze_leaf_image", return_value=unc_analysis):
        u_resp = client.post(
            "/api/v1/analyze-and-advise",
            files={"file": ("leaf.png", _textured_png(), "image/png")},
        )
    assert u_resp.status_code == 200
    assert u_resp.json()["data"]["status"] == "abstained_entry_guard"
    assert fake_p.calls == 0

    # 6. Provider failure returns safe provider_unavailable payload
    set_llm_provider(_FakeProvider(error=LLMTimeoutError("timeout")))
    with patch("app.api.advise.retrieve_evidence", return_value=_sample_retrieval()):
        fail_resp = client.post("/api/v1/advise", json={"query": "early blight symptoms", "class_index": 1})
    assert fail_resp.status_code == 200
    assert fail_resp.json()["data"]["status"] == "provider_unavailable"
    assert fail_resp.json()["data"]["advisory"] is None
