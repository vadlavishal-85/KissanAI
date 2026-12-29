"""Fail-closed central LLM entry guard for KisanAI (Phase 5, Step 2).

The LLM provider MUST NOT be invoked unless EVERY applicable check in this module passes.
Never trusts client-supplied class indices, collection names, evidence IDs, or approval flags.
"""

import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional, Set

from ..core.config import PROJECT_ROOT
from ..schemas.prediction import PredictionData
from ..schemas.retrieval import RetrievalData
from .llm_provider import LLMProvider, is_llm_enabled
from .retrieval_service import SUPPORTED_EVIDENCE_CLASSES

logger = logging.getLogger(__name__)

# Production safety collection pinned explicitly (cannot be bypassed by caller input).
REQUIRED_PRODUCTION_COLLECTION = "kisanai_tomato_kb_safe_v2"


@dataclass(frozen=True)
class LLMGuardDecision:
    """Outcome of evaluating the central fail-closed LLM entry guard."""

    allowed: bool
    reason_code: str
    user_message: str


@lru_cache(maxsize=1)
def _load_default_quarantined_ids() -> frozenset[str]:
    """Load unsafe quarantined legacy chunk IDs from local manifest if present."""
    manifest_path = PROJECT_ROOT / "data" / "documents" / "processed" / "quarantine_manifest_v2.json"
    if not manifest_path.is_file():
        return frozenset()
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return frozenset(
            str(entry["chunk_id"])
            for entry in data.get("entries", [])
            if not entry.get("is_safe") and entry.get("chunk_id")
        )
    except Exception:
        logger.warning("Could not load quarantine manifest; falling back to empty cache.")
        return frozenset()


@lru_cache(maxsize=1)
def _load_default_candidate_ids() -> frozenset[str]:
    """Load unapproved candidate evidence IDs so they can never enter LLM prompts."""
    ids: set[str] = set()
    cand_dir = PROJECT_ROOT / "data" / "documents" / "candidates"
    for fname in ("candidate_evidence_v1.json", "supported_classes_evidence_v1.json"):
        fpath = cand_dir / fname
        if not fpath.is_file():
            continue
        try:
            data = json.loads(fpath.read_text(encoding="utf-8"))
            for item in data.get("candidates", []):
                cid = item.get("candidate_id") or item.get("evidence_id")
                if cid:
                    ids.add(str(cid))
        except Exception:
            logger.warning("Could not load candidate file %s for guard cache.", fname)
    return frozenset(ids)


def evaluate_llm_entry_guard(
    retrieval: RetrievalData,
    is_image_flow: bool = False,
    prediction: Optional[PredictionData] = None,
    supported_class: Optional[bool] = None,
    requested_class_index: Optional[int] = None,
    provider: Optional[LLMProvider] = None,
    quarantined_ids: Optional[Set[str]] = None,
    candidate_ids: Optional[Set[str]] = None,
) -> LLMGuardDecision:
    """Evaluate all mandatory fail-closed conditions before allowing LLM invocation."""
    # 1. Provider enabled check.
    if not is_llm_enabled(provider=provider):
        return LLMGuardDecision(
            allowed=False,
            reason_code="llm_disabled",
            user_message=(
                "AI-generated advisory summaries are currently disabled. "
                "Verified source excerpts are shown directly where available."
            ),
        )

    # 2. Image-flow prediction reliability & supported-class checks (server-derived only).
    if is_image_flow:
        if prediction is None or prediction.uncertainty is None:
            return LLMGuardDecision(
                allowed=False,
                reason_code="missing_prediction_uncertainty",
                user_message=(
                    "Prediction reliability could not be verified, so no disease-specific "
                    "advice was generated. Please upload a clearer tomato leaf photograph."
                ),
            )
        if prediction.uncertainty.status != "accepted":
            return LLMGuardDecision(
                allowed=False,
                reason_code=f"prediction_{prediction.uncertainty.status}",
                user_message=prediction.uncertainty.message,
            )
        if supported_class is not True or (
            prediction.prediction.class_index not in SUPPORTED_EVIDENCE_CLASSES
        ):
            return LLMGuardDecision(
                allowed=False,
                reason_code="unsupported_disease_class",
                user_message=(
                    f"Approved local evidence is currently unavailable for class "
                    f"{prediction.prediction.class_index} ({prediction.prediction.disease_name}). "
                    "No disease-specific advice was generated."
                ),
            )

    # 3. Disease-specific class gate for text-only requests carrying a class filter.
    for cls_idx in (requested_class_index, retrieval.class_index):
        if cls_idx is not None and cls_idx not in SUPPORTED_EVIDENCE_CLASSES:
            return LLMGuardDecision(
                allowed=False,
                reason_code="unsupported_disease_class",
                user_message=(
                    f"Approved local evidence is currently unavailable for class {cls_idx}. "
                    "No disease-specific advice was generated."
                ),
            )

    # 4. Exact production collection check.
    if retrieval.collection_name != REQUIRED_PRODUCTION_COLLECTION:
        return LLMGuardDecision(
            allowed=False,
            reason_code="non_production_collection",
            user_message=(
                "Retrieved records did not come from the approved production knowledge base. "
                "Advisory generation was aborted safely."
            ),
        )

    # 5. Query-intent / OOD gate check.
    if retrieval.query_intent_status != "in_domain":
        return LLMGuardDecision(
            allowed=False,
            reason_code=f"query_intent_{retrieval.query_intent_status}",
            user_message=(
                retrieval.message
                or "This question could not be verified as tomato agriculture related."
            ),
        )

    # 6. Evidence sufficiency check.
    if retrieval.evidence_status != "sufficient" or not retrieval.results:
        return LLMGuardDecision(
            allowed=False,
            reason_code=f"evidence_{retrieval.evidence_status}",
            user_message=(
                retrieval.message
                or "Approved evidence is insufficient to generate reliable agricultural advice."
            ),
        )

    # 7. Approved-record allowlist: block quarantined IDs, candidate IDs, or missing provenance.
    q_ids = quarantined_ids if quarantined_ids is not None else _load_default_quarantined_ids()
    c_ids = candidate_ids if candidate_ids is not None else _load_default_candidate_ids()
    for item in retrieval.results:
        if item.chunk_id in q_ids:
            return LLMGuardDecision(
                allowed=False,
                reason_code="quarantined_evidence_detected",
                user_message=(
                    "Quarantined legacy evidence was detected in retrieved records. "
                    "Advisory generation was blocked for safety."
                ),
            )
        if item.chunk_id in c_ids:
            return LLMGuardDecision(
                allowed=False,
                reason_code="candidate_evidence_detected",
                user_message=(
                    "Unapproved candidate evidence was detected in retrieved records. "
                    "Advisory generation was blocked for safety."
                ),
            )
        if not (item.source_id or "").strip() or not (item.section_or_page or "").strip():
            return LLMGuardDecision(
                allowed=False,
                reason_code="missing_evidence_provenance",
                user_message=(
                    "Retrieved evidence lacked required source provenance. "
                    "Advisory generation was blocked for safety."
                ),
            )

    return LLMGuardDecision(
        allowed=True,
        reason_code="all_checks_passed",
        user_message="All safety and evidence checks passed.",
    )
