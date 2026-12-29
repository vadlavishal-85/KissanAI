"""Tests for deterministic evidence-only farmer advisory fallback (no LLM required)."""

import asyncio

from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES
from app.schemas.prediction import (
    ModelMetadata,
    PredictionClassScore,
    PredictionData,
    PredictionUncertainty,
)
from app.schemas.retrieval import RetrievalData, RetrievedEvidence
from app.services.evidence_advisory_builder import build_deterministic_evidence_advisory
from app.services.llm_advisory_service import generate_grounded_advisory
from app.services.llm_entry_guard import REQUIRED_PRODUCTION_COLLECTION
from app.services.llm_provider import DisabledLLMProvider, LLMProvider, LLMTimeoutError
from app.services.prediction_service import CONFIDENCE_DISCLAIMER
from app.services.retrieval_service import RETRIEVAL_DISCLAIMER


class _FailingProvider(LLMProvider):
    provider_name = "mock_fail"

    async def generate_json(self, system_prompt: str, user_prompt: str):
        raise LLMTimeoutError("simulated timeout")


def _pred(class_index: int, status: str = "accepted") -> PredictionData:
    cname = CLASS_NAMES[class_index]
    top = [
        PredictionClassScore(
            class_index=class_index,
            class_name=cname,
            disease_name=READABLE_DISEASE_NAMES[cname],
            confidence=0.87,
        )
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
            status=status,  # type: ignore[arg-type]
            is_reliable_for_advisory=(status == "accepted"),
            top1_score=0.87,
            top2_score=0.05,
            margin=0.82,
            entropy=0.4,
            normalized_entropy=0.17,
            num_classes=10,
            is_calibrated=False,
            thresholds_validated=False,
            calibration_status="uncalibrated_no_validation_data",
            prediction_consistency="not_available_single_pass",
            reasons=[] if status == "accepted" else ["uncertain"],
            message="Accepted." if status == "accepted" else "Please retake photo.",
        ),
        disclaimer=CONFIDENCE_DISCLAIMER,
    )


def _ev(chunk_id: str, text: str, class_index: int, page: str) -> RetrievedEvidence:
    return RetrievedEvidence(
        chunk_id=chunk_id,
        text=text,
        source_id="niphm_aesa_ipm_tomato_2014",
        source_title="AESA based IPM package for Tomato",
        publisher="NIPHM",
        source_url="https://niphm.gov.in/IPMPackages/Tomato-R.pdf",
        publication_date="2014-01",
        retrieval_date="2026-12-25",
        section_or_page=page,
        class_indices=[class_index],
        class_names=[CLASS_NAMES[class_index]],
        distance=0.15,
        similarity_score=0.85,
        evidence_status="sufficient",
    )


def _ret(results, class_index=1, intent="in_domain", ev_status="sufficient", col=REQUIRED_PRODUCTION_COLLECTION):
    return RetrievalData(
        query="tomato leaf issue",
        class_index=class_index,
        class_name=CLASS_NAMES[class_index] if class_index is not None else None,
        results=results,
        result_count=len(results),
        evidence_status=ev_status,  # type: ignore[arg-type]
        message="ok",
        embedding_model="intfloat/multilingual-e5-small",
        collection_name=col,
        distance_metric="cosine",
        min_similarity=0.35,
        query_intent_status=intent,  # type: ignore[arg-type]
        query_intent_score=0.08 if intent == "in_domain" else -0.05,
        relevance_status="relevant" if results else "low_relevance",
        disclaimer=RETRIEVAL_DISCLAIMER,
    )


def test_bacterial_spot_slices_out_bacterial_wilt_and_unsafe_lines() -> None:
    text = (
        "6) Bacterial leaf spot:\n"
        "Disease symptoms:\n"
        "• Infected leaves show small, brown, water soaked, circular spots surrounded with yellowish halo.\n"
        "• Spray captafol 2 g/L immediately.\n"
        "Survival and spread:\n"
        "Primary: Bacterial cells survive on infected plant debris and seed.\n"
        "Secondary: Bacterial cells transmitted through rain splash\n"
        "Favourable conditions:\n"
        "• Moist weather and splattering rains\n"
        "7) Bacterial wilt:\n"
        "Disease symptoms:\n"
        "• Rapid and complete wilting of normal grown up plants.\n"
    )
    adv = build_deterministic_evidence_advisory(
        retrieval=_ret([_ev("chk_bs", text, 0, "page 51")], class_index=0),
        prediction=_pred(0),
    )
    assert adv is not None
    assert adv.mode == "evidence_fallback"
    assert any("yellowish halo" in s for s in adv.symptoms)
    assert not any("captafol" in s.lower() for s in adv.symptoms)
    assert not any("complete wilting" in s.lower() for s in adv.symptoms)
    assert any("rain splash" in s.lower() for s in adv.spread_and_survival)
    assert any("splattering rains" in s.lower() for s in adv.favourable_conditions)
    assert adv.verified_citations[0].section_or_page == "page 51"


def test_early_blight_includes_source_note_and_never_invents_precautions() -> None:
    text = (
        "5) Early blight:\n"
        "Disease symptoms:\n"
        "• Spots enlarge, concentric rings in a bull’s eye pattern can be seen.\n"
        "Survival and spread:\n"
        "Primary: The fungus spends the winter in infected plant debris in or on the soil.\n"
        "Favourable conditions:\n"
        "• Warm, rainy and wet weather\n"
    )
    adv = build_deterministic_evidence_advisory(
        retrieval=_ret([_ev("chk_eb", text, 1, "page 50")], class_index=1),
        prediction=_pred(1),
    )
    assert adv is not None
    assert any("bull" in s.lower() for s in adv.symptoms)
    assert len(adv.source_notes) == 1
    assert "late blight fungus" in adv.source_notes[0].lower()
    assert adv.precautions == []
    assert any("preventive management steps" in m.lower() for m in adv.missing_sections)


def test_healthy_class_9_and_unsupported_classes_handled_safely() -> None:
    healthy_adv = build_deterministic_evidence_advisory(
        retrieval=_ret([], class_index=9, intent="not_evaluated", ev_status="insufficient"),
        prediction=_pred(9),
    )
    assert healthy_adv is not None
    assert healthy_adv.mode == "healthy_visual_only"
    assert healthy_adv.identification_summary.startswith(
        "The model prediction indicates a healthy-looking tomato leaf."
    )
    assert healthy_adv.symptoms == []

    for cls in (2, 3, 6):
        unsup_adv = build_deterministic_evidence_advisory(
            retrieval=_ret([], class_index=cls, intent="not_evaluated", ev_status="insufficient"),
            prediction=_pred(cls),
        )
        assert unsup_adv is not None
        assert unsup_adv.mode == "unsupported_disease"
        assert unsup_adv.symptoms == []
        assert unsup_adv.precautions == []


def test_gemini_disabled_and_timeout_fall_back_to_deterministic_evidence() -> None:
    ev = _ev(
        "chk_eb_1",
        "5) Early blight:\nDisease symptoms:\n• Small, black lesions mostly on older foliage.\n",
        1,
        "page 50",
    )
    ret = _ret([ev], class_index=1)

    res_disabled = asyncio.run(
        generate_grounded_advisory(
            query="early blight symptoms",
            retrieval=ret,
            prediction=_pred(1),
            is_image_flow=True,
            supported_class=True,
            provider=DisabledLLMProvider(),
        )
    )
    assert res_disabled.status == "llm_disabled"
    assert res_disabled.advisory is None
    assert res_disabled.evidence_advisory is not None
    assert res_disabled.evidence_advisory.mode == "evidence_fallback"
    assert len(res_disabled.citations) == 1

    res_fail = asyncio.run(
        generate_grounded_advisory(
            query="early blight symptoms",
            retrieval=ret,
            prediction=_pred(1),
            is_image_flow=True,
            supported_class=True,
            provider=_FailingProvider(),
        )
    )
    assert res_fail.status == "provider_unavailable"
    assert res_fail.advisory is None
    assert res_fail.evidence_advisory is not None
    assert res_fail.evidence_advisory.mode == "evidence_fallback"


def test_tainted_evidence_and_ood_never_populate_evidence_advisory() -> None:
    ood_adv = build_deterministic_evidence_advisory(
        retrieval=_ret([], class_index=None, intent="out_of_domain", ev_status="insufficient"),
    )
    assert ood_adv is None

    res_quar = asyncio.run(
        generate_grounded_advisory(
            query="early blight",
            retrieval=_ret([_ev("chk_quar_9", "5) Early blight:\n• Bad.", 1, "page 50")], class_index=1),
            provider=_FailingProvider(),
            quarantined_ids={"chk_quar_9"},
        )
    )
    assert res_quar.status == "abstained_entry_guard"
    assert res_quar.evidence_advisory is None
