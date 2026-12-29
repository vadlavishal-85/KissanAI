"""Strict provenance, licensing, and approval-lifecycle schemas for KisanAI evidence."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

EvidenceApprovalState = Literal[
    "candidate",
    "pending_source_verification",
    "pending_licensing_review",
    "pending_human_review",
    "approved_diagnostic",
    "approved_cultural_ipm",
    "quarantined",
    "rejected",
]

SourceVerificationStatus = Literal[
    "verified_full_content",
    "verified_search_summary",
    "verified_metadata_only",
    "unverified",
    "inaccessible",
]

FullSourceInspectionStatus = Literal[
    "inspected",
    "partial",
    "not_inspected",
    "unknown",
]

LicensingStatus = Literal[
    "open_license_verified",
    "paraphrase_citation_approved",
    "restrictive_all_rights_reserved",
    "restrictive_internal_circulation_only",
    "restrictive_terms_governed",
    "unclear_pending_review",
    "unverified",
]

SafetyReviewStatus = Literal[
    "passed_deterministic_filter",
    "failed_deterministic_filter",
    "quarantined_legacy_content",
    "pending",
]

HumanReviewStatus = Literal[
    "approved",
    "pending",
    "changes_requested",
    "rejected",
]


class EvidenceSourceMetadata(BaseModel):
    """Separated source-level metadata for full traceability and reuse auditing."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    title: str
    author_or_institution: str
    publication_date: Optional[str] = None
    url_or_doi: Optional[str] = None
    source_type: str
    accessible: Optional[bool] = None
    tomato_specific: Optional[bool] = None
    source_verification_status: SourceVerificationStatus = "unverified"
    full_source_inspection_status: FullSourceInspectionStatus = "unknown"
    licensing_status: LicensingStatus = "unverified"


class EvidenceGovernanceRecord(BaseModel):
    """Evidence-summary provenance record governed by the approval lifecycle."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    source_id: str
    secondary_source_ids: List[str] = Field(default_factory=list)
    source_title: Optional[str] = None
    author_or_institution: Optional[str] = None
    publication_date: Optional[str] = None
    url_or_doi: Optional[str] = None
    source_type: Optional[str] = None
    tomato_specific: Optional[bool] = None
    class_index: int
    class_name: str
    section_or_page: Optional[str] = None
    evidence_category: str
    summary: str
    approval_state: EvidenceApprovalState = "candidate"
    source_verification_status: SourceVerificationStatus = "unverified"
    full_source_inspection_status: FullSourceInspectionStatus = "unknown"
    licensing_status: LicensingStatus = "unverified"
    safety_review_status: SafetyReviewStatus = "pending"
    human_review_status: HumanReviewStatus = "pending"
    known_uncertainty: Optional[str] = None
    review_date: Optional[str] = None


class PromotionCheckResult(BaseModel):
    """Independent, non-collapsed gate outcomes for a single evidence record."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    class_index: int
    structural_valid: bool
    source_accessible_and_verified: bool
    licensing_cleared: bool
    safety_screen_passed: bool
    metadata_safety_flagged: bool
    human_approved: bool
    eligible_for_human_review: bool
    eligible_for_production: bool
    recommended_state: EvidenceApprovalState
    blocking_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
