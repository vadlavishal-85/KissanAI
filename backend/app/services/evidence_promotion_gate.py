"""Reusable production-promotion validation gate for KisanAI agricultural evidence.

Keeps source accessibility, source verification, licensing/reuse clearance,
deterministic content safety, metadata safety, and human subject-matter review
strictly SEPARATE. A passing deterministic safety filter NEVER automatically
promotes evidence to an approved production state.
"""

import re
from typing import Mapping, Optional, Set

from ..models.efficientnet_classifier import CLASS_NAMES
from ..schemas.evidence_governance import (
    EvidenceApprovalState,
    EvidenceGovernanceRecord,
    EvidenceSourceMetadata,
    PromotionCheckResult,
)
from .evidence_safety import assess_text_safety

_URL_OR_DOI_RE = re.compile(r"^(?:https?://\S+|doi:\s*10\.\d{4,}/\S+|10\.\d{4,}/\S+)$", re.IGNORECASE)
_CLEARED_LICENSES = frozenset({"open_license_verified", "paraphrase_citation_approved"})


def _is_valid_url_or_doi(value: Optional[str]) -> bool:
    if not value:
        return False
    return bool(_URL_OR_DOI_RE.match(value.strip()))


def evaluate_promotion_gate(
    record: EvidenceGovernanceRecord,
    source_map: Mapping[str, EvidenceSourceMetadata],
    seen_evidence_ids: Optional[Set[str]] = None,
    quarantined_ids: Optional[Set[str]] = None,
) -> PromotionCheckResult:
    """Evaluate all independent promotion gates and return actionable errors."""
    blocking: list[str] = []
    warnings: list[str] = []
    structural_ok = True
    source_ok = True
    licensing_ok = True
    safety_ok = True
    metadata_flagged = False
    human_ok = False

    # 1. Evidence ID presence, uniqueness & quarantine check.
    eid = (record.evidence_id or "").strip()
    if not eid:
        structural_ok = False
        blocking.append("missing_evidence_id: evidence_id is required.")
    elif seen_evidence_ids is not None:
        if eid in seen_evidence_ids:
            structural_ok = False
            blocking.append(f"duplicate_evidence_id: '{eid}' already seen.")
        seen_evidence_ids.add(eid)

    if (quarantined_ids and eid in quarantined_ids) or record.approval_state == "quarantined":
        safety_ok = False
        blocking.append(f"quarantined_record: '{eid}' is quarantined and cannot be promoted.")

    if record.approval_state == "rejected":
        structural_ok = False
        blocking.append(f"rejected_record: '{eid}' has approval_state='rejected'.")

    # 2. Source ID & reference resolution.
    sid = (record.source_id or "").strip()
    src = source_map.get(sid) if sid else None
    if not sid:
        structural_ok = False
        source_ok = False
        blocking.append("missing_source_id: source_id is required.")
    elif src is None:
        structural_ok = False
        source_ok = False
        blocking.append(f"unresolved_source_id: source_id '{sid}' not found in source registry.")
    else:
        for sec_id in record.secondary_source_ids:
            if sec_id not in source_map:
                structural_ok = False
                source_ok = False
                blocking.append(
                    f"unresolved_secondary_source_id: '{sec_id}' not found in source registry."
                )

    ref_url = record.url_or_doi or (src.url_or_doi if src else None)
    if not _is_valid_url_or_doi(ref_url):
        structural_ok = False
        source_ok = False
        blocking.append(
            f"invalid_source_reference: url_or_doi '{ref_url}' must be a valid HTTP(S) URL or DOI."
        )

    # 3. Official 10-class ID and exact name match.
    if not (0 <= record.class_index < len(CLASS_NAMES)):
        structural_ok = False
        blocking.append(
            f"invalid_class_index: {record.class_index} is outside official range 0..{len(CLASS_NAMES) - 1}."
        )
    else:
        expected_name = CLASS_NAMES[record.class_index]
        if record.class_name != expected_name:
            structural_ok = False
            blocking.append(
                f"class_name_mismatch: got '{record.class_name}', expected '{expected_name}' for class {record.class_index}."
            )

    # 4. Required provenance fields.
    if not (record.summary or "").strip():
        structural_ok = False
        blocking.append("missing_summary: evidence summary text is required.")
    if not (record.section_or_page or "").strip():
        structural_ok = False
        blocking.append("missing_provenance: section_or_page reference is required.")
    if not (record.evidence_category or "").strip():
        structural_ok = False
        blocking.append("missing_evidence_category: evidence_category is required.")
    if src is not None and not (src.author_or_institution or "").strip():
        structural_ok = False
        blocking.append("missing_author_or_institution: source issuing institution is required.")

    # 5. Source accessibility & full-content verification (kept separate from licensing!).
    if src is not None and src.accessible is False:
        source_ok = False
        blocking.append(f"source_inaccessible: source '{sid}' is marked inaccessible.")
    if record.source_verification_status != "verified_full_content":
        source_ok = False
        blocking.append(
            f"incomplete_source_verification: status='{record.source_verification_status}' "
            "(requires 'verified_full_content')."
        )
    if record.full_source_inspection_status != "inspected":
        source_ok = False
        blocking.append(
            f"full_source_not_inspected: inspection='{record.full_source_inspection_status}' "
            "(requires 'inspected')."
        )

    # 6. Licensing / reuse clearance (separate from source verification!).
    if record.licensing_status not in _CLEARED_LICENSES:
        licensing_ok = False
        blocking.append(
            f"licensing_unresolved: licensing_status='{record.licensing_status}' "
            "(requires 'open_license_verified' or 'paraphrase_citation_approved')."
        )

    # 7. Deterministic content-safety screening on farmer-facing summary.
    summary_safety = assess_text_safety(record.summary)
    if not summary_safety.is_safe:
        safety_ok = False
        blocking.append(
            f"safety_filter_failed: status='{summary_safety.status}', "
            f"indicators={summary_safety.risk_indicators}."
        )
    if record.safety_review_status in ("failed_deterministic_filter", "quarantined_legacy_content"):
        safety_ok = False
        blocking.append(
            f"safety_review_blocked: safety_review_status='{record.safety_review_status}'."
        )

    # 8. Screen reviewer-only metadata fields so risky content cannot bypass safety review.
    metadata_blobs = [record.known_uncertainty or "", record.section_or_page or ""]
    meta_indicators: set[str] = set()
    for blob in metadata_blobs:
        if blob.strip():
            meta_check = assess_text_safety(blob)
            if not meta_check.is_safe:
                meta_indicators.update(meta_check.risk_indicators)
    if meta_indicators:
        metadata_flagged = True
        warnings.append(
            "metadata_risk_content_detected: reviewer-only metadata contains safety-filter terms "
            f"{sorted(meta_indicators)}; ensure these never leak into farmer-facing output."
        )
        if record.human_review_status != "approved":
            safety_ok = False
            blocking.append(
                "metadata_safety_unreviewed: risky content found in metadata without human sign-off "
                f"({sorted(meta_indicators)})."
            )

    # 9. Human subject-matter approval (passing deterministic filter NEVER auto-approves!).
    if record.human_review_status == "approved":
        human_ok = True
    else:
        blocking.append(
            f"human_review_required: human_review_status='{record.human_review_status}' "
            "(deterministic safety pass alone cannot approve production promotion)."
        )

    # Structural validity + farmer-facing summary safety allow routing to human review.
    eligible_for_human = (
        structural_ok
        and summary_safety.is_safe
        and not (quarantined_ids and eid in quarantined_ids)
        and record.approval_state not in ("quarantined", "rejected")
    )
    eligible_for_prod = (
        structural_ok and source_ok and licensing_ok and safety_ok and human_ok
    )

    # Assign explicit lifecycle state (never auto-promote to approved_* without human sign-off).
    if not safety_ok and (
        not summary_safety.is_safe
        or (quarantined_ids and eid in quarantined_ids)
        or record.approval_state == "quarantined"
    ):
        rec_state: EvidenceApprovalState = "quarantined"
    elif not structural_ok:
        rec_state = "rejected"
    elif not source_ok:
        rec_state = "pending_source_verification"
    elif not licensing_ok:
        rec_state = "pending_licensing_review"
    elif not human_ok:
        rec_state = "pending_human_review"
    else:
        rec_state = (
            "approved_cultural_ipm"
            if "cultural" in record.evidence_category.lower()
            else "approved_diagnostic"
        )

    return PromotionCheckResult(
        evidence_id=eid or "<missing>",
        class_index=record.class_index,
        structural_valid=structural_ok,
        source_accessible_and_verified=source_ok,
        licensing_cleared=licensing_ok,
        safety_screen_passed=safety_ok,
        metadata_safety_flagged=metadata_flagged,
        human_approved=human_ok,
        eligible_for_human_review=eligible_for_human,
        eligible_for_production=eligible_for_prod,
        recommended_state=rec_state,
        blocking_reasons=blocking,
        warnings=warnings,
    )
