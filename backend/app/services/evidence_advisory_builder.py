"""Deterministic, evidence-only agricultural advisory builder for KisanAI.

Provides farmer-friendly structured sections (identification, symptoms, causes,
spread & survival, favourable conditions, precautions, safe management) STRICTLY
from already-approved `safe_v2` chunks when Gemini is disabled, unavailable, or fails.

Strict safety guarantees:
- Never invents symptoms, pathogens, causes, precautions, treatments, or dosages.
- Scopes multi-disease PDF pages to ONLY the target disease heading.
- Runs `assess_text_safety()` on every extracted bullet line.
- Treats class 9 (Healthy) distinctly as a visual-only indication, never as a disease
  or as independently verified by the knowledge base.
- Explicitly marks missing sections rather than filling them with assumptions.
"""

import re
from typing import Dict, List, Optional, Tuple

from ..models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES
from ..schemas.llm_advisory import (
    AdvisoryCitation,
    DeterministicEvidenceAdvisory,
)
from ..schemas.prediction import PredictionData
from ..schemas.retrieval import RetrievalData, RetrievedEvidence
from .evidence_safety import assess_text_safety
from .retrieval_service import SUPPORTED_EVIDENCE_CLASSES

# Exact PDF section headings belonging to each supported class inside NIPHM AESA IPM Tomato (2014).
# Prevents sibling diseases on the same PDF page from leaking into the wrong class advisory.
_CLASS_HEADING_SCOPES: Dict[int, Dict[str, Tuple[str, ...]]] = {
    0: {
        "start": (r"6\)\s*Bacterial leaf spot:",),
        "stop": (r"7\)\s*Bacterial wilt:", r"8\)\s*Leaf curl:"),
    },
    1: {
        "start": (r"5\)\s*Early blight:",),
        "stop": (r"6\)\s*Bacterial leaf spot:",),
    },
    4: {
        "start": (r"3\)\s*Septoria leaf spot:",),
        "stop": (r"4\)\s*Bacterial stem and fruit canker:",),
    },
    5: {
        "start": (r"5\)\s*Red spider mites:", r"Damage symptoms:"),
        "stop": (r"Root knot nematode|III\.\s*ECOLOGICAL",),
    },
    7: {
        "start": (r"8\)\s*Leaf curl:", r"4\)\s*Whitefly:", r"D\.\s*Yellow/blue pan water/sticky traps:"),
        "stop": (r"9\)\s*Mosaic:", r"5\)\s*Red spider mites:", r"E\.\s*Light traps:", r"F\.\s*Nematode extraction:"),
    },
    8: {
        "start": (r"9\)\s*Mosaic:", r"Survival and spread:"),
        "stop": (r"10\)\s*Tomato spotted wilt disease:",),
    },
}

# Verified pathogen/causal statements stated explicitly in the approved NIPHM safe_v2 chunks.
_VERIFIED_CAUSE_FROM_SAFE_V2: Dict[int, str] = {
    0: "Bacterial pathogen described in the NIPHM tomato package (survives in seed, infected debris, and solanaceous weeds).",
    1: "Fungal pathogen described in the NIPHM tomato package (survives in infected plant debris in or on soil and can be seed-borne).",
    4: "Fungal pathogen producing mycelium/conidia in pycnidia, as documented in the NIPHM tomato package.",
    5: "Red spider mite pest (polyphagous pest documented to feed on more than 100 plant species including cucurbits, brinjal, and okra).",
    7: "Leaf curl virus transmitted by the whitefly insect vector, as documented in the NIPHM tomato package.",
    8: "Mosaic virus spread mechanically by contact, as documented in the NIPHM tomato package.",
}

_SOURCE_NOTE_BY_CLASS: Dict[int, List[str]] = {
    1: [
        "Note: Page 50 of the original NIPHM source contains a sentence referencing 'late blight fungus' on transplants; "
        "that line is reproduced from the source document only and is not verified as an Early Blight causal claim."
    ],
}

_NO_IMAGE_OBS_NOTE = (
    "These are general symptoms documented in approved agricultural sources for this disease. "
    "They are not guaranteed observations from your uploaded photograph."
)

_EXPERT_ESCALATION = (
    "Consult a local agricultural extension officer or plant protection specialist to confirm the "
    "condition in the field before taking major crop-management action."
)


def _clean_line(line: str) -> str:
    cleaned = re.sub(r"^[•\-\*\u2022\s]+", "", line.strip())
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _is_noise_line(line: str) -> bool:
    if not line or len(line) < 10:
        return True
    low = line.lower()
    if low.startswith(("http://", "https://", "photo by:", "photos by:", "*for management", "disease symptoms", "damage symptoms", "symptom on plant", "symptoms on ")):
        return True
    if re.match(r"^\d+[\.\)]\s*https?://", low):
        return True
    if re.match(r"^\d+\s*$", low) or re.match(r"^[\d\s\.]+$", low):
        return True
    return False


def _slice_scoped_text(raw_text: str, class_index: Optional[int], page_hint: str) -> str:
    """Slice multi-disease NIPHM pages to keep ONLY text belonging to the target class."""
    if class_index is None or class_index not in _CLASS_HEADING_SCOPES:
        return raw_text

    scope = _CLASS_HEADING_SCOPES[class_index]
    text = raw_text

    # Special safe handling for page 53 Mosaic chunk (starts directly under Mosaic's Survival and spread).
    if class_index == 8 and "53" in page_hint:
        stop_m = re.search(r"10\)\s*Tomato spotted wilt disease:", text, flags=re.IGNORECASE)
        return text[: stop_m.start()] if stop_m else text

    # Special safe handling for page 22 whitefly trap paragraph (exclude nematode/light traps).
    if class_index == 7 and "22" in page_hint:
        start_m = re.search(r"D\.\s*Yellow/blue pan water/sticky traps:", text, flags=re.IGNORECASE)
        stop_m = re.search(r"E\.\s*Light traps:", text, flags=re.IGNORECASE)
        if start_m:
            return text[start_m.start() : stop_m.start()] if stop_m else text[start_m.start() :]

    # For page 43 (whitefly & spider mite), pick the matching pest section.
    if class_index == 7 and "43" in page_hint:
        stop_m = re.search(r"5\)\s*Red spider mites:", text, flags=re.IGNORECASE)
        start_m = re.search(r"4\)\s*Whitefly:", text, flags=re.IGNORECASE)
        if start_m:
            return text[start_m.start() : stop_m.start()] if stop_m else text[start_m.start() :]
        return text[: stop_m.start()] if stop_m else text

    if class_index == 5 and "43" in page_hint:
        start_m = re.search(r"5\)\s*Red spider mites:", text, flags=re.IGNORECASE)
        return text[start_m.start() :] if start_m else ""

    # Standard heading slice for pages 49, 50, 51, 52.
    best_start: Optional[int] = None
    for pat in scope["start"]:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m and (best_start is None or m.start() < best_start):
            best_start = m.start()
    if best_start is not None:
        text = text[best_start:]

    for pat in scope["stop"]:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            text = text[: m.start()]
            break

    return text


def _extract_sections_from_text(text: str) -> Dict[str, List[str]]:
    """Classify scoped NIPHM chunk lines into structured evidence-backed buckets."""
    buckets: Dict[str, List[str]] = {
        "symptoms": [],
        "spread": [],
        "conditions": [],
        "precautions": [],
        "management": [],
    }
    current = "symptoms"
    # Merge wrapped lines carefully while preserving bullet boundaries.
    raw_lines = [ln.strip() for ln in text.splitlines()]
    buffer = ""

    def flush(bucket_name: str, val: str) -> None:
        cleaned = _clean_line(val)
        if _is_noise_line(cleaned):
            return
        # Re-verify line safety deterministically before showing to farmers.
        if not assess_text_safety(cleaned).is_safe:
            return
        if cleaned not in buckets[bucket_name]:
            buckets[bucket_name].append(cleaned)

    for ln in raw_lines:
        if not ln:
            if buffer:
                flush(current, buffer)
                buffer = ""
            continue
        low = ln.lower()
        if re.match(r"^(disease symptoms|damage symptoms)\s*:", low):
            if buffer:
                flush(current, buffer)
                buffer = ""
            current = "symptoms"
            continue
        if re.match(r"^survival and spread\s*:", low):
            if buffer:
                flush(current, buffer)
                buffer = ""
            current = "spread"
            continue
        if re.match(r"^favourable conditions\s*:", low):
            if buffer:
                flush(current, buffer)
                buffer = ""
            current = "conditions"
            continue
        if re.match(r"^natural enemies", low):
            if buffer:
                flush(current, buffer)
                buffer = ""
            current = "management"
            continue
        if low.startswith("d. yellow/blue pan water/sticky traps:"):
            if buffer:
                flush(current, buffer)
                buffer = ""
            current = "precautions"
            # Keep trap guidance concise and non-chemical.
            remainder = ln.split(":", 1)[1].strip()
            if remainder:
                buffer = remainder
            continue
        if re.match(r"^(biology|life cycle)\s*:", low):
            if buffer:
                flush(current, buffer)
                buffer = ""
            current = "management"
            continue

        if _is_noise_line(ln):
            if buffer:
                flush(current, buffer)
                buffer = ""
            continue

        if ln.startswith(("•", "-", "*", "\u2022")) or re.match(r"^(primary|secondary|predators|parasitoids|egg|nymph|adult)\s*:", low):
            if buffer:
                flush(current, buffer)
            buffer = ln
        else:
            buffer = f"{buffer} {ln}".strip() if buffer else ln

    if buffer:
        flush(current, buffer)

    return buckets


def _dedupe(items: List[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def build_deterministic_evidence_advisory(
    retrieval: RetrievalData,
    prediction: Optional[PredictionData] = None,
    llm_mode: str = "evidence_fallback",
) -> Optional[DeterministicEvidenceAdvisory]:
    """Build a strictly evidence-grounded farmer advisory without calling any LLM.

    Returns None only for out-of-domain queries so unrelated topics never display
    tomato disease guidance.
    """
    if retrieval.query_intent_status == "out_of_domain":
        return None

    class_index: Optional[int] = (
        prediction.prediction.class_index if prediction is not None else retrieval.class_index
    )
    disease_name: Optional[str] = None
    if prediction is not None:
        disease_name = prediction.prediction.disease_name
    elif class_index is not None and 0 <= class_index < len(CLASS_NAMES):
        disease_name = READABLE_DISEASE_NAMES[CLASS_NAMES[class_index]]

    # 1. Special handling for Healthy class (index 9): NOT a disease and NOT verified by KB.
    if class_index == 9:
        return DeterministicEvidenceAdvisory(
            mode="healthy_visual_only",
            disease_class_index=9,
            disease_name="Healthy",
            identification_summary=(
                "The model prediction indicates a healthy-looking tomato leaf. "
                "This visual assessment does not prove the plant is disease-free, "
                "and healthy-class reference evidence has not yet been added to KisanAI's "
                "approved knowledge base."
            ),
            symptoms_note=(
                "No disease symptoms are asserted. Visual inspection of the actual plant "
                "remains necessary because early infections may not be visible in a single photo."
            ),
            symptoms=[],
            causes=[],
            spread_and_survival=[],
            favourable_conditions=[],
            precautions=[],
            safe_management=[
                "Continue observing plants regularly for any new leaf spots, yellowing, curling, or webbing.",
                _EXPERT_ESCALATION,
            ],
            missing_sections=[
                "Approved healthy-leaf reference evidence is not yet included in the local knowledge base.",
            ],
            source_notes=[],
            verified_citations=[],
            evidence_language="en",
        )

    # 2. Special handling for unsupported disease classes ({2, 3, 6}).
    if class_index is not None and class_index not in SUPPORTED_EVIDENCE_CLASSES:
        label = disease_name or f"Class {class_index}"
        return DeterministicEvidenceAdvisory(
            mode="unsupported_disease",
            disease_class_index=class_index,
            disease_name=label,
            identification_summary=(
                f"The visual model suggested {label}, which is not yet covered by approved "
                "evidence in KisanAI's knowledge base. No disease-specific advisory can be "
                "verified safely right now."
            ),
            symptoms_note=_NO_IMAGE_OBS_NOTE,
            symptoms=[],
            causes=[],
            spread_and_survival=[],
            favourable_conditions=[],
            precautions=[],
            safe_management=[
                _EXPERT_ESCALATION,
                "Take multiple clear, daylight photos showing both upper and lower leaf surfaces when seeking expert review.",
            ],
            missing_sections=[
                f"Approved symptoms, causal details, spread information, precautions, and safe management for {label} are not yet available in KisanAI's verified knowledge base.",
            ],
            source_notes=[],
            verified_citations=[],
            evidence_language="en",
        )

    # 3. Prediction uncertainty/abstention stops disease-specific advisory.
    if prediction is not None and prediction.uncertainty is not None and prediction.uncertainty.status != "accepted":
        return DeterministicEvidenceAdvisory(
            mode="insufficient_evidence",
            disease_class_index=class_index,
            disease_name=disease_name,
            identification_summary=(
                "The uploaded photo did not produce a sufficiently reliable visual prediction "
                "to show disease-specific guidance. Please upload a clearer, well-lit close-up "
                "of a single tomato leaf."
            ),
            symptoms_note=_NO_IMAGE_OBS_NOTE,
            symptoms=[],
            causes=[],
            spread_and_survival=[],
            favourable_conditions=[],
            precautions=[],
            safe_management=[
                "Retake the photograph in bright, even daylight with the affected leaf filling most of the frame.",
                _EXPERT_ESCALATION,
            ],
            missing_sections=[
                "Disease-specific guidance was withheld because the visual prediction was uncertain.",
            ],
            source_notes=[],
            verified_citations=[],
            evidence_language="en",
        )

    # 4. No retrieved approved chunks -> honest insufficient-evidence explanation.
    if not retrieval.results:
        return DeterministicEvidenceAdvisory(
            mode="insufficient_evidence",
            disease_class_index=class_index,
            disease_name=disease_name,
            identification_summary=(
                "KisanAI could not find sufficient approved agricultural evidence for this "
                "request, so no unverified disease advice is shown."
            ),
            symptoms_note=_NO_IMAGE_OBS_NOTE,
            symptoms=[],
            causes=[],
            spread_and_survival=[],
            favourable_conditions=[],
            precautions=[],
            safe_management=[_EXPERT_ESCALATION],
            missing_sections=["No approved source excerpts matched this query in the safe knowledge base."],
            source_notes=[],
            verified_citations=[],
            evidence_language="en",
        )

    # 5. Extract structured facts strictly from approved `safe_v2` chunks.
    symptoms: List[str] = []
    spread: List[str] = []
    conditions: List[str] = []
    precautions: List[str] = []
    management: List[str] = []
    citations: List[AdvisoryCitation] = []
    seen_cids = set()

    for chunk in retrieval.results:
        scoped = _slice_scoped_text(chunk.text, class_index, chunk.section_or_page)
        extracted = _extract_sections_from_text(scoped)
        symptoms.extend(extracted["symptoms"])
        spread.extend(extracted["spread"])
        conditions.extend(extracted["conditions"])
        precautions.extend(extracted["precautions"])
        management.extend(extracted["management"])

        if chunk.chunk_id not in seen_cids:
            seen_cids.add(chunk.chunk_id)
            citations.append(
                AdvisoryCitation(
                    chunk_id=chunk.chunk_id,
                    source_id=chunk.source_id,
                    source_title=chunk.source_title,
                    section_or_page=chunk.section_or_page,
                    source_url=chunk.source_url,
                )
            )

    symptoms = _dedupe(symptoms)[:8]
    spread = _dedupe(spread)[:6]
    conditions = _dedupe(conditions)[:6]
    precautions = _dedupe(precautions)[:5]
    management = _dedupe(management)[:6]
    # Filter overly long/noisy biology lines from management.
    management = [m for m in management if len(m) <= 280]
    management.append(_EXPERT_ESCALATION)

    causes: List[str] = []
    if class_index in _VERIFIED_CAUSE_FROM_SAFE_V2:
        causes.append(_VERIFIED_CAUSE_FROM_SAFE_V2[class_index])

    missing: List[str] = []
    if not symptoms:
        missing.append("Symptom details are not available in the retrieved approved excerpts.")
    if not causes:
        missing.append("Verified causal organism details are not available in the retrieved approved excerpts.")
    if not spread:
        missing.append("Survival and spread details are not included in the currently approved excerpts for this topic.")
    if not conditions:
        missing.append("Favourable environmental conditions are not listed in the currently approved excerpts for this topic.")
    if not precautions:
        missing.append(
            "Specific preventive management steps from the referenced NIPHM management pages are not yet included "
            "in the approved safe knowledge base."
        )

    id_summary = (
        f"Preliminary visual screening points to {disease_name}. Structured facts below are drawn "
        "directly from KisanAI's approved agricultural evidence (original English source excerpts)."
        if disease_name
        else "Structured agricultural facts below are drawn directly from KisanAI's approved evidence (original English source excerpts)."
    )

    return DeterministicEvidenceAdvisory(
        mode=llm_mode,
        disease_class_index=class_index,
        disease_name=disease_name,
        identification_summary=id_summary,
        symptoms_note=_NO_IMAGE_OBS_NOTE,
        symptoms=symptoms,
        causes=causes,
        spread_and_survival=spread,
        favourable_conditions=conditions,
        precautions=precautions,
        safe_management=management,
        missing_sections=missing,
        source_notes=list(_SOURCE_NOTE_BY_CLASS.get(class_index or -1, [])),
        verified_citations=citations,
        evidence_language="en",
    )
