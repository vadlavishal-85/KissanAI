"""Evidence-grounded LLM advisory orchestration service for KisanAI (Phase 5, Step 2).

Coordinates:
1. Language resolution (`en`, `hi`, `te`).
2. Central fail-closed LLM entry guard.
3. Evidence-only prompt construction (strict field allowlist).
4. Provider invocation (with optional explicit fallback).
5. Strict JSON parsing & Pydantic validation (`extra="forbid"`).
6. Exact citation allowlist validation against supplied approved chunks.
7. Post-generation `assess_text_safety()` + metadata-leakage screening across EVERY
   farmer-visible generated text field (including Hindi/Telugu risky terms).
"""

import json
import logging
import re
from typing import Dict, List, Optional, Set, Tuple

from pydantic import ValidationError

from ..schemas.llm_advisory import (
    AdvisoryCitation,
    AdvisoryLanguage,
    AdvisoryResponseData,
    LLMGeneratedAdvisory,
    RequestedLanguage,
    SafetyValidationSummary,
)
from ..schemas.prediction import PredictionData
from ..schemas.retrieval import RetrievalData, RetrievedEvidence
from .evidence_advisory_builder import build_deterministic_evidence_advisory
from .evidence_safety import assess_text_safety
from .llm_entry_guard import evaluate_llm_entry_guard
from .llm_prompts import build_evidence_only_prompts, detect_response_language
from .llm_provider import (
    LLMDisabledError,
    LLMProvider,
    LLMProviderError,
    invoke_with_optional_fallback,
)
from .sarvam_translation_service import is_sarvam_configured, translate_batch

logger = logging.getLogger(__name__)

BASE_SAFETY_NOTICE = (
    "KisanAI advisory summaries are generated only from approved retrieved agricultural "
    "documents and are NOT confirmed diagnoses, laboratory confirmations, or regulated "
    "pesticide prescriptions. Current active evidence is English-only and limited in scope. "
    "Consult a qualified agricultural expert before taking critical crop management actions."
)

# Extra multilingual prohibited/antibiotic/chemical patterns checked alongside English assess_text_safety().
_MULTILINGUAL_UNSAFE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("hi_antibiotic", re.compile(r"एंटीबायोटिक|स्ट्रेप्टोसाइक्लिन|एग्रीमाइसिन")),
    ("hi_banned_chem", re.compile(r"कैप्टाफॉल|फोरेट|कार्बोफ्यूरान|डायमेथोएट")),
    ("te_antibiotic", re.compile(r"యాంటీబయాటిక్|స్ట్రెప్టోసైక్లిన్|అగ్రిమైసిన్")),
    ("te_banned_chem", re.compile(r"క్యాప్టాఫాల్|ఫోరేట్|కార్బోఫ్యూరాన్|డైమెథోయేట్")),
)

# Internal/reviewer-only terms that must NEVER appear in farmer-facing generated output.
_INTERNAL_LEAK_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("reviewer_metadata_leak", re.compile(
        r"quarantine_manifest|known_uncertainty|metadata_risk_content_detected|"
        r"validated_for_production|chroma_db|gemini_api_key|groq_api_key|llm_api_key|"
        r"system_prompt|\.pth\b|kisanai_tomato_kb_",
        re.IGNORECASE,
    )),
)


def _strip_optional_json_fence(raw_text: str) -> str:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _check_generated_output_safety(advisory: LLMGeneratedAdvisory) -> Tuple[bool, List[str]]:
    """Run deterministic safety & leakage checks across ALL farmer-visible text fields."""
    fields: List[str] = [
        advisory.prediction_explanation or "",
        advisory.uncertainty_notice,
        advisory.advisory_summary,
        *advisory.observed_symptoms,
        *advisory.evidence_based_recommendations,
        *advisory.precautions,
        *advisory.unsupported_topics,
    ]
    indicators: Set[str] = set()
    for text in fields:
        if not text or not text.strip():
            continue
        safety = assess_text_safety(text)
        if not safety.is_safe:
            indicators.update(safety.risk_indicators)
        for label, pat in _MULTILINGUAL_UNSAFE_PATTERNS:
            if pat.search(text):
                indicators.add(label)
        for label, pat in _INTERNAL_LEAK_PATTERNS:
            if pat.search(text):
                indicators.add(label)
    return (len(indicators) == 0), sorted(indicators)


def _verify_citations(
    cited_ids: List[str],
    evidence_map: Dict[str, RetrievedEvidence],
) -> Tuple[List[AdvisoryCitation], List[str]]:
    verified: List[AdvisoryCitation] = []
    dropped: List[str] = []
    seen: Set[str] = set()
    for cid in cited_ids:
        norm = (cid or "").strip()
        if not norm or norm in seen:
            continue
        seen.add(norm)
        item = evidence_map.get(norm)
        if item is None:
            dropped.append(norm)
            continue
        verified.append(
            AdvisoryCitation(
                chunk_id=item.chunk_id,
                source_id=item.source_id,
                source_title=item.source_title,
                section_or_page=item.section_or_page,
                source_url=item.source_url,
            )
        )
    return verified, dropped


async def _translate_evidence_advisory_with_sarvam(
    ev_adv: Optional[object],
    language: AdvisoryLanguage,
) -> Tuple[Optional[object], Optional[str], Optional[str], Optional[str]]:
    """Translate farmer-facing deterministic evidence advisory fields via Sarvam AI.

    Preserves class IDs, chunk IDs, source URLs, and numeric confidence values untouched.
    """
    if ev_adv is None or language == "en" or not is_sarvam_configured():
        return ev_adv, None, None, None

    from ..schemas.llm_advisory import DeterministicEvidenceAdvisory

    if not isinstance(ev_adv, DeterministicEvidenceAdvisory):
        return ev_adv, None, None, None

    flat: List[str] = []
    # Fixed single fields
    fixed_keys = ("disease_name", "identification_summary", "symptoms_note")
    fixed_slots: List[Tuple[str, int]] = []
    for k in fixed_keys:
        val = getattr(ev_adv, k)
        if isinstance(val, str) and val.strip():
            fixed_slots.append((k, len(flat)))
            flat.append(val)

    list_keys = (
        "symptoms",
        "causes",
        "spread_and_survival",
        "favourable_conditions",
        "precautions",
        "safe_management",
        "missing_sections",
    )
    list_slices: Dict[str, Tuple[int, int]] = {}
    for k in list_keys:
        items = getattr(ev_adv, k) or []
        start = len(flat)
        for item in items:
            flat.append(str(item))
        list_slices[k] = (start, len(flat))

    if not flat:
        return ev_adv, None, None, None

    res = await translate_batch(
        texts=flat,
        source_language="en-IN",
        target_language=language,
    )
    if (
        res.status not in ("translated", "unchanged")
        or len(res.translations) != len(flat)
        or any(x is None for x in res.translations)
    ):
        return (
            ev_adv,
            "failed",
            "sarvam",
            f"Sarvam AI translation failed ({res.status}). Showing verified English evidence honestly without relabeling.",
        )

    tr = [str(x) for x in res.translations]
    updates: Dict[str, object] = {"evidence_language": language}
    for k, idx in fixed_slots:
        updates[k] = tr[idx]
    for k, (start, end) in list_slices.items():
        if end > start:
            updates[k] = tr[start:end]

    return ev_adv.model_copy(update=updates), "translated", "sarvam", None


async def _translate_llm_advisory_with_sarvam(
    advisory: LLMGeneratedAdvisory,
    language: AdvisoryLanguage,
) -> Tuple[LLMGeneratedAdvisory, Optional[str], Optional[str], Optional[str]]:
    """Translate Gemini-generated English advisory fields to hi-IN/te-IN via Sarvam AI."""
    if language == "en" or not is_sarvam_configured():
        return advisory, None, None, None

    flat: List[str] = []
    pred_idx: Optional[int] = None
    if advisory.prediction_explanation and advisory.prediction_explanation.strip():
        pred_idx = len(flat)
        flat.append(advisory.prediction_explanation)
    unc_idx = len(flat)
    flat.append(advisory.uncertainty_notice)
    sum_idx = len(flat)
    flat.append(advisory.advisory_summary)

    list_keys = (
        "observed_symptoms",
        "evidence_based_recommendations",
        "precautions",
        "unsupported_topics",
    )
    slices: Dict[str, Tuple[int, int]] = {}
    for k in list_keys:
        items = getattr(advisory, k) or []
        start = len(flat)
        for item in items:
            flat.append(str(item))
        slices[k] = (start, len(flat))

    res = await translate_batch(
        texts=flat,
        source_language="en-IN",
        target_language=language,
    )
    if (
        res.status not in ("translated", "unchanged")
        or len(res.translations) != len(flat)
        or any(x is None for x in res.translations)
    ):
        return (
            advisory,
            "failed",
            "sarvam",
            f"Sarvam AI translation failed ({res.status}). Showing the verified English advisory honestly without relabeling.",
        )

    tr = [str(x) for x in res.translations]
    updates: Dict[str, object] = {
        "language": language,
        "uncertainty_notice": tr[unc_idx],
        "advisory_summary": tr[sum_idx],
    }
    if pred_idx is not None:
        updates["prediction_explanation"] = tr[pred_idx]
    for k, (start, end) in slices.items():
        if end > start:
            updates[k] = tr[start:end]

    return advisory.model_copy(update=updates), "translated", "sarvam", None


async def generate_grounded_advisory(
    query: str,
    retrieval: RetrievalData,
    requested_language: RequestedLanguage = "auto",
    is_image_flow: bool = False,
    prediction: Optional[PredictionData] = None,
    supported_class: Optional[bool] = None,
    requested_class_index: Optional[int] = None,
    provider: Optional[LLMProvider] = None,
    fallback_provider: Optional[LLMProvider] = None,
    quarantined_ids: Optional[Set[str]] = None,
    candidate_ids: Optional[Set[str]] = None,
) -> AdvisoryResponseData:
    """Apply entry guard, invoke provider, validate schema/citations/safety, return payload."""
    language: AdvisoryLanguage = detect_response_language(query=query, requested=requested_language)

    # 1. Central fail-closed LLM entry guard.
    guard = evaluate_llm_entry_guard(
        retrieval=retrieval,
        is_image_flow=is_image_flow,
        prediction=prediction,
        supported_class=supported_class,
        requested_class_index=requested_class_index,
        provider=provider,
        quarantined_ids=quarantined_ids,
        candidate_ids=candidate_ids,
    )
    if not guard.allowed:
        top_status = "llm_disabled" if guard.reason_code == "llm_disabled" else "abstained_entry_guard"
        # Never extract fallback advisory from tainted, quarantined, candidate, or non-production chunks.
        unsafe_evidence_reasons = {
            "quarantined_evidence_detected",
            "candidate_evidence_detected",
            "non_production_collection",
            "missing_evidence_provenance",
            "query_intent_out_of_domain",
        }
        ev_adv = (
            None
            if guard.reason_code in unsafe_evidence_reasons
            else build_deterministic_evidence_advisory(
                retrieval=retrieval,
                prediction=prediction,
                llm_mode="evidence_fallback",
            )
        )
        tr_status_fb: Optional[str] = None
        tr_provider_fb: Optional[str] = None
        tr_note_fb: Optional[str] = None
        if ev_adv is not None and provider is None and language in ("hi", "te") and is_sarvam_configured():
            ev_adv, tr_status_fb, tr_provider_fb, tr_note_fb = (
                await _translate_evidence_advisory_with_sarvam(ev_adv, language)
            )
        return AdvisoryResponseData(
            status=top_status,
            language=language,
            disease_prediction=prediction,
            retrieval=retrieval,
            advisory=None,
            evidence_advisory=ev_adv,
            citations=ev_adv.verified_citations if ev_adv is not None else [],
            safety_validation=SafetyValidationSummary(
                entry_guard_passed=False,
                entry_guard_reason=guard.reason_code,
                llm_called=False,
                citations_verified=bool(ev_adv and ev_adv.verified_citations),
            ),
            safety_notice=guard.user_message,
            translation_status=tr_status_fb,
            translation_provider=tr_provider_fb,
            translation_note=tr_note_fb,
        )

    # 2. Build concise evidence-only prompts (strict allowlist; no reviewer metadata).
    # When Sarvam is configured in production (provider is None) for Hindi/Telugu,
    # run Gemini in English and translate the verified output via Sarvam AI.
    use_sarvam_pipeline = (
        language in ("hi", "te")
        and provider is None
        and is_sarvam_configured()
    )
    prompt_language: AdvisoryLanguage = "en" if use_sarvam_pipeline else language
    system_prompt, user_prompt = build_evidence_only_prompts(
        query=query,
        language=prompt_language,
        evidence=retrieval.results,
        prediction=prediction,
    )
    evidence_map = {item.chunk_id: item for item in retrieval.results}

    # 3. Call configured provider (optional explicit fallback only).
    try:
        raw_result = await invoke_with_optional_fallback(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            primary=provider,
            fallback=fallback_provider,
        )
    except LLMDisabledError:
        ev_adv = build_deterministic_evidence_advisory(
            retrieval=retrieval,
            prediction=prediction,
            llm_mode="evidence_fallback",
        )
        return AdvisoryResponseData(
            status="llm_disabled",
            language=language,
            disease_prediction=prediction,
            retrieval=retrieval,
            advisory=None,
            evidence_advisory=ev_adv,
            citations=ev_adv.verified_citations if ev_adv is not None else [],
            safety_validation=SafetyValidationSummary(
                entry_guard_passed=True,
                entry_guard_reason=guard.reason_code,
                llm_called=False,
                citations_verified=bool(ev_adv and ev_adv.verified_citations),
            ),
            safety_notice="Showing verified evidence-based guidance directly without AI summarization.",
        )
    except LLMProviderError:
        ev_adv = build_deterministic_evidence_advisory(
            retrieval=retrieval,
            prediction=prediction,
            llm_mode="evidence_fallback",
        )
        tr_status_fb = None
        tr_provider_fb = None
        tr_note_fb = None
        if ev_adv is not None and provider is None and language in ("hi", "te") and is_sarvam_configured():
            ev_adv, tr_status_fb, tr_provider_fb, tr_note_fb = (
                await _translate_evidence_advisory_with_sarvam(ev_adv, language)
            )
        return AdvisoryResponseData(
            status="provider_unavailable",
            language=language,
            disease_prediction=prediction,
            retrieval=retrieval,
            advisory=None,
            evidence_advisory=ev_adv,
            citations=ev_adv.verified_citations if ev_adv is not None else [],
            safety_validation=SafetyValidationSummary(
                entry_guard_passed=True,
                entry_guard_reason=guard.reason_code,
                llm_called=True,
                citations_verified=bool(ev_adv and ev_adv.verified_citations),
            ),
            safety_notice=(
                "The AI summarization service is temporarily unavailable. "
                "Verified evidence-based guidance is shown below."
            ),
            translation_status=tr_status_fb,
            translation_provider=tr_provider_fb,
            translation_note=tr_note_fb,
        )

    # 4. Strict JSON parsing & Pydantic validation (never expose raw provider output).
    try:
        parsed_obj = json.loads(_strip_optional_json_fence(raw_result.raw_text))
        if not isinstance(parsed_obj, dict):
            raise ValueError("Top-level LLM JSON must be an object.")
        advisory = LLMGeneratedAdvisory.model_validate(parsed_obj)
    except (json.JSONDecodeError, ValidationError, ValueError):
        logger.warning("LLM provider '%s' returned invalid JSON or schema.", raw_result.provider)
        return AdvisoryResponseData(
            status="provider_unavailable",
            language=language,
            disease_prediction=prediction,
            retrieval=retrieval,
            advisory=None,
            citations=[],
            safety_validation=SafetyValidationSummary(
                entry_guard_passed=True,
                entry_guard_reason=guard.reason_code,
                llm_called=True,
                provider_used=raw_result.provider,
            ),
            safety_notice=(
                "The advisory service returned an invalid response format and it was rejected safely. "
                "Please rely on the retrieved source excerpts or consult an agricultural expert."
            ),
        )

    # 5. Deterministic output safety & reviewer-metadata leakage screening on ALL fields.
    is_safe, safety_indicators = _check_generated_output_safety(advisory)
    if not is_safe:
        logger.warning(
            "Blocked unsafe LLM output from provider '%s': %s",
            raw_result.provider,
            safety_indicators,
        )
        return AdvisoryResponseData(
            status="blocked_unsafe_output",
            language=language,
            disease_prediction=prediction,
            retrieval=retrieval,
            advisory=None,
            citations=[],
            safety_validation=SafetyValidationSummary(
                entry_guard_passed=True,
                entry_guard_reason=guard.reason_code,
                llm_called=True,
                provider_used=raw_result.provider,
                output_safety_passed=False,
                output_safety_indicators=safety_indicators,
                citations_verified=False,
            ),
            safety_notice=(
                "The generated advisory was blocked because it failed KisanAI's safety or "
                "metadata-isolation checks. No unverified recommendation was shown."
            ),
        )

    # 6. Citation allowlist verification against supplied approved evidence only.
    verified_citations, dropped_citations = _verify_citations(
        cited_ids=advisory.cited_chunk_ids,
        evidence_map=evidence_map,
    )
    if advisory.status == "grounded":
        if not verified_citations or dropped_citations:
            return AdvisoryResponseData(
                status="abstained_llm_insufficient",
                language=language,
                disease_prediction=prediction,
                retrieval=retrieval,
                advisory=None,
                citations=[],
                safety_validation=SafetyValidationSummary(
                    entry_guard_passed=True,
                    entry_guard_reason=guard.reason_code,
                    llm_called=True,
                    provider_used=raw_result.provider,
                    output_safety_passed=True,
                    citations_verified=False,
                    dropped_invalid_citations=dropped_citations,
                ),
                safety_notice=(
                    "The generated advisory lacked valid citations matching the approved "
                    "retrieved evidence and was withheld for traceability."
                ),
            )
    else:
        # LLM honestly abstained / refused OOD — still preserve safe structured refusal.
        return AdvisoryResponseData(
            status="abstained_llm_insufficient",
            language=language,
            disease_prediction=prediction,
            retrieval=retrieval,
            advisory=advisory,
            citations=verified_citations,
            safety_validation=SafetyValidationSummary(
                entry_guard_passed=True,
                entry_guard_reason=guard.reason_code,
                llm_called=True,
                provider_used=raw_result.provider,
                output_safety_passed=True,
                citations_verified=(not dropped_citations),
                dropped_invalid_citations=dropped_citations,
            ),
            safety_notice=BASE_SAFETY_NOTICE,
        )

    # Preserve requested/detected language cleanly; translate via Sarvam when enabled.
    ev_adv = build_deterministic_evidence_advisory(
        retrieval=retrieval,
        prediction=prediction,
        llm_mode="gemini_supplement",
    )
    tr_status: Optional[str] = None
    tr_provider: Optional[str] = None
    tr_note: Optional[str] = None
    provider_label = raw_result.provider
    if use_sarvam_pipeline:
        advisory, tr_status, tr_provider, tr_note = await _translate_llm_advisory_with_sarvam(
            advisory, language
        )
        if tr_status == "translated":
            # Defense-in-depth safety check on translated text.
            tr_safe, tr_indicators = _check_generated_output_safety(advisory)
            if not tr_safe:
                return AdvisoryResponseData(
                    status="blocked_unsafe_output",
                    language=language,
                    disease_prediction=prediction,
                    retrieval=retrieval,
                    advisory=None,
                    citations=[],
                    safety_validation=SafetyValidationSummary(
                        entry_guard_passed=True,
                        entry_guard_reason=guard.reason_code,
                        llm_called=True,
                        provider_used=f"{raw_result.provider}+sarvam",
                        output_safety_passed=False,
                        output_safety_indicators=tr_indicators,
                        citations_verified=False,
                    ),
                    safety_notice=(
                        "The translated advisory was blocked because it failed KisanAI's "
                        "safety or metadata-isolation checks."
                    ),
                    translation_status="translated",
                    translation_provider="sarvam",
                )
            provider_label = f"{raw_result.provider}+sarvam"
            ev_adv, _, _, _ = await _translate_evidence_advisory_with_sarvam(ev_adv, language)

    return AdvisoryResponseData(
        status="advisory_generated",
        language=language,
        disease_prediction=prediction,
        retrieval=retrieval,
        advisory=advisory,
        evidence_advisory=ev_adv,
        citations=verified_citations,
        safety_validation=SafetyValidationSummary(
            entry_guard_passed=True,
            entry_guard_reason=guard.reason_code,
            llm_called=True,
            provider_used=provider_label,
            output_safety_passed=True,
            citations_verified=True,
            dropped_invalid_citations=[],
        ),
        safety_notice=BASE_SAFETY_NOTICE,
        translation_status=tr_status,
        translation_provider=tr_provider,
        translation_note=tr_note,
    )
