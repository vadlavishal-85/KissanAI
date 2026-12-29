"""Tests for Phase 4 Step 5 evidence provenance, lifecycle, and promotion gates."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.models.efficientnet_classifier import CLASS_NAMES  # noqa: E402
from app.schemas.evidence_governance import (  # noqa: E402
    EvidenceGovernanceRecord,
    EvidenceSourceMetadata,
)
from app.services.evidence_promotion_gate import evaluate_promotion_gate  # noqa: E402
from validate_evidence_governance import load_all_candidate_sources_and_records  # noqa: E402


def _valid_source(sid: str = "src_ok") -> EvidenceSourceMetadata:
    return EvidenceSourceMetadata(
        source_id=sid,
        title="Verified Tomato Reference",
        author_or_institution="Test Agricultural University",
        publication_date="2024-01",
        url_or_doi="https://example.org/tomato",
        source_type="university_extension",
        accessible=True,
        tomato_specific=True,
        source_verification_status="verified_full_content",
        full_source_inspection_status="inspected",
        licensing_status="paraphrase_citation_approved",
    )


def _valid_record(**overrides) -> EvidenceGovernanceRecord:
    base = dict(
        evidence_id="ev_001",
        source_id="src_ok",
        source_title="Verified Tomato Reference",
        author_or_institution="Test Agricultural University",
        publication_date="2024-01",
        url_or_doi="https://example.org/tomato",
        source_type="university_extension",
        tomato_specific=True,
        class_index=1,
        class_name=CLASS_NAMES[1],
        section_or_page="Symptoms section",
        evidence_category="diagnostic",
        summary="Early blight produces concentric bull's-eye rings on older tomato leaves.",
        approval_state="pending_human_review",
        source_verification_status="verified_full_content",
        full_source_inspection_status="inspected",
        licensing_status="paraphrase_citation_approved",
        safety_review_status="passed_deterministic_filter",
        human_review_status="approved",
        known_uncertainty="None noted.",
        review_date="2026-12-25",
    )
    base.update(overrides)
    return EvidenceGovernanceRecord(**base)


def test_valid_fully_approved_record_passes_all_gates() -> None:
    res = evaluate_promotion_gate(_valid_record(), {"src_ok": _valid_source()}, set())
    assert res.structural_valid is True
    assert res.source_accessible_and_verified is True
    assert res.licensing_cleared is True
    assert res.safety_screen_passed is True
    assert res.metadata_safety_flagged is False
    assert res.human_approved is True
    assert res.eligible_for_production is True
    assert res.recommended_state == "approved_diagnostic"
    assert res.blocking_reasons == []


def test_duplicate_evidence_id_rejected() -> None:
    seen = {"ev_001"}
    res = evaluate_promotion_gate(_valid_record(), {"src_ok": _valid_source()}, seen)
    assert res.structural_valid is False
    assert res.eligible_for_production is False
    assert any("duplicate_evidence_id" in r for r in res.blocking_reasons)


def test_missing_and_unresolved_source_ids_rejected() -> None:
    res_missing = evaluate_promotion_gate(_valid_record(source_id=""), {"src_ok": _valid_source()})
    assert res_missing.structural_valid is False
    assert any("missing_source_id" in r for r in res_missing.blocking_reasons)

    res_unknown = evaluate_promotion_gate(_valid_record(source_id="nope"), {"src_ok": _valid_source()})
    assert res_unknown.structural_valid is False
    assert any("unresolved_source_id" in r for r in res_unknown.blocking_reasons)


def test_invalid_source_reference_and_missing_provenance_rejected() -> None:
    bad_url = evaluate_promotion_gate(
        _valid_record(url_or_doi="not-a-url"), {"src_ok": _valid_source()}
    )
    assert bad_url.structural_valid is False
    assert any("invalid_source_reference" in r for r in bad_url.blocking_reasons)

    missing_sec = evaluate_promotion_gate(
        _valid_record(section_or_page=""), {"src_ok": _valid_source()}
    )
    assert missing_sec.structural_valid is False
    assert any("missing_provenance" in r for r in missing_sec.blocking_reasons)


def test_invalid_class_id_and_name_mismatch_rejected() -> None:
    bad_idx = evaluate_promotion_gate(
        _valid_record(class_index=12), {"src_ok": _valid_source()}
    )
    assert bad_idx.structural_valid is False
    assert any("invalid_class_index" in r for r in bad_idx.blocking_reasons)

    mismatch = evaluate_promotion_gate(
        _valid_record(class_index=1, class_name=CLASS_NAMES[2]), {"src_ok": _valid_source()}
    )
    assert mismatch.structural_valid is False
    assert any("class_name_mismatch" in r for r in mismatch.blocking_reasons)
    assert len(CLASS_NAMES) == 10


def test_unresolved_licensing_and_incomplete_source_verification_block_production() -> None:
    lic = evaluate_promotion_gate(
        _valid_record(licensing_status="unclear_pending_review"), {"src_ok": _valid_source()}
    )
    assert lic.structural_valid is True
    assert lic.licensing_cleared is False
    assert lic.eligible_for_production is False
    assert lic.recommended_state == "pending_licensing_review"

    ver = evaluate_promotion_gate(
        _valid_record(
            source_verification_status="verified_search_summary",
            full_source_inspection_status="not_inspected",
        ),
        {"src_ok": _valid_source()},
    )
    assert ver.source_accessible_and_verified is False
    assert ver.eligible_for_production is False
    assert ver.recommended_state == "pending_source_verification"


def test_safety_filter_and_quarantined_records_rejected() -> None:
    unsafe = evaluate_promotion_gate(
        _valid_record(summary="Spray captafol @0.2% on tomato leaves."),
        {"src_ok": _valid_source()},
    )
    assert unsafe.safety_screen_passed is False
    assert unsafe.eligible_for_production is False
    assert unsafe.recommended_state == "quarantined"

    q_id = evaluate_promotion_gate(
        _valid_record(evidence_id="chk_6a062807a4e3cc24"),
        {"src_ok": _valid_source()},
        quarantined_ids={"chk_6a062807a4e3cc24"},
    )
    assert q_id.safety_screen_passed is False
    assert q_id.eligible_for_production is False
    assert q_id.recommended_state == "quarantined"


def test_safety_filter_pass_never_auto_approves_without_human_review() -> None:
    pending_hr = evaluate_promotion_gate(
        _valid_record(
            safety_review_status="passed_deterministic_filter",
            human_review_status="pending",
        ),
        {"src_ok": _valid_source()},
    )
    assert pending_hr.safety_screen_passed is True
    assert pending_hr.human_approved is False
    assert pending_hr.eligible_for_human_review is True
    assert pending_hr.eligible_for_production is False
    assert pending_hr.recommended_state == "pending_human_review"


def test_metadata_only_risky_content_cannot_bypass_safety_review() -> None:
    rec = _valid_record(
        summary="Use disease-free certified seeds and stake tomato plants.",
        known_uncertainty="Excluded Streptocycline antibiotic spray @ 0.1g/lit from source.",
        human_review_status="pending",
    )
    res = evaluate_promotion_gate(rec, {"src_ok": _valid_source()})
    assert res.metadata_safety_flagged is True
    assert res.safety_screen_passed is False
    assert res.eligible_for_production is False
    assert any("metadata_safety_unreviewed" in r for r in res.blocking_reasons)


def test_all_29_candidate_records_validated_and_none_auto_approved() -> None:
    cand_dir = PROJECT_ROOT / "data" / "documents" / "candidates"
    src_map, records = load_all_candidate_sources_and_records(cand_dir)
    assert len(records) == 29

    seen: set[str] = set()
    prod_approved = 0
    struct_ok = 0
    human_elig = 0
    for rec in records:
        res = evaluate_promotion_gate(rec, src_map, seen_evidence_ids=seen)
        assert res.eligible_for_production is False, f"{rec.evidence_id} must NOT auto-approve!"
        prod_approved += int(res.eligible_for_production)
        struct_ok += int(res.structural_valid)
        human_elig += int(res.eligible_for_human_review)

    assert len(seen) == 29
    assert struct_ok == 29
    assert human_elig == 29
    assert prod_approved == 0
