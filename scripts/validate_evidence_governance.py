"""Read-only governance validation report across KisanAI candidate evidence (Phase 4 Step 5).

Does NOT modify, repair, or delete any source registry, candidate file, processed chunk,
or ChromaDB collection. Writes its report solely under git-ignored `data/evaluation/results/`.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas.evidence_governance import (  # noqa: E402
    EvidenceGovernanceRecord,
    EvidenceSourceMetadata,
    FullSourceInspectionStatus,
    LicensingStatus,
    PromotionCheckResult,
    SourceVerificationStatus,
)
from app.services.evidence_promotion_gate import evaluate_promotion_gate  # noqa: E402


def _map_step3_verification(status: str) -> Tuple[SourceVerificationStatus, FullSourceInspectionStatus]:
    low = (status or "").lower()
    if low == "verified_web_content":
        return "verified_full_content", "partial"
    if "local_pdf" in low:
        return "verified_full_content", "inspected"
    if "search_summary" in low or "summary" in low:
        return "verified_search_summary", "partial"
    if "metadata" in low:
        return "verified_metadata_only", "not_inspected"
    return "unverified", "not_inspected"


def _map_licensing(raw: str) -> LicensingStatus:
    low = (raw or "").lower()
    if "internal_circulation" in low:
        return "restrictive_internal_circulation_only"
    if "all_rights_reserved" in low:
        return "restrictive_all_rights_reserved"
    if "terms_governed" in low:
        return "restrictive_terms_governed"
    if "open_access" in low or "unclear" in low:
        return "unclear_pending_review"
    return "unverified"


def load_all_candidate_sources_and_records(
    candidates_dir: Path,
) -> Tuple[Dict[str, EvidenceSourceMetadata], List[EvidenceGovernanceRecord]]:
    """Normalize Step 3 (11) and Step 4 (18) candidate files read-only into governance records."""
    source_map: Dict[str, EvidenceSourceMetadata] = {}
    records: List[EvidenceGovernanceRecord] = []

    # Step 3 sources (classes 2, 3, 6, 9)
    s3_src = json.loads((candidates_dir / "candidate_sources_v1.json").read_text(encoding="utf-8"))
    for s in s3_src["sources"]:
        ver, insp = _map_step3_verification(s.get("verification_status", ""))
        source_map[s["candidate_source_id"]] = EvidenceSourceMetadata(
            source_id=s["candidate_source_id"],
            title=s["title"],
            author_or_institution=s["author_or_institution"],
            publication_date=s.get("publication_date"),
            url_or_doi=s.get("url_or_doi"),
            source_type=s.get("source_type", "unknown"),
            accessible=s.get("accessible"),
            tomato_specific=s.get("tomato_specific"),
            source_verification_status=ver,
            full_source_inspection_status=insp,
            licensing_status=_map_licensing(s.get("licensing_status", "")),
        )

    # Step 4 sources (classes 0, 1, 4, 5, 7, 8)
    s4_src = json.loads((candidates_dir / "supported_classes_sources_v1.json").read_text(encoding="utf-8"))
    for s in s4_src["sources"]:
        full_insp = bool(s.get("full_source_inspected"))
        ver: SourceVerificationStatus = "verified_full_content" if full_insp else "verified_search_summary"
        insp: FullSourceInspectionStatus = "inspected" if full_insp else "not_inspected"
        source_map[s["candidate_source_id"]] = EvidenceSourceMetadata(
            source_id=s["candidate_source_id"],
            title=s["title"],
            author_or_institution=s["author_or_institution"],
            publication_date=s.get("publication_date"),
            url_or_doi=s.get("url_or_doi"),
            source_type=s.get("source_type", "unknown"),
            accessible=s.get("accessible"),
            tomato_specific=s.get("tomato_specific"),
            source_verification_status=ver,
            full_source_inspection_status=insp,
            licensing_status=_map_licensing(s.get("licensing_status", "")),
        )

    # Step 3 evidence (11 records)
    s3_ev = json.loads((candidates_dir / "candidate_evidence_v1.json").read_text(encoding="utf-8"))
    for c in s3_ev["candidates"]:
        refs = c["source_refs"]
        primary_id = refs[0]["candidate_source_id"]
        secondary_ids = [r["candidate_source_id"] for r in refs[1:]]
        sec_label = "; ".join(f"{r['candidate_source_id']}:{r['section_or_page']}" for r in refs)
        src = source_map.get(primary_id)
        records.append(
            EvidenceGovernanceRecord(
                evidence_id=c["candidate_id"],
                source_id=primary_id,
                secondary_source_ids=secondary_ids,
                source_title=src.title if src else None,
                author_or_institution=src.author_or_institution if src else None,
                publication_date=src.publication_date if src else None,
                url_or_doi=src.url_or_doi if src else None,
                source_type=src.source_type if src else None,
                tomato_specific=src.tomato_specific if src else None,
                class_index=c["class_index"],
                class_name=c["class_name"],
                section_or_page=sec_label,
                evidence_category=c["evidence_category"],
                summary=c["summary"],
                approval_state="candidate",
                source_verification_status=src.source_verification_status if src else "unverified",
                full_source_inspection_status=src.full_source_inspection_status if src else "unknown",
                licensing_status=src.licensing_status if src else "unverified",
                safety_review_status="pending",
                human_review_status="pending",
                known_uncertainty=c.get("uncertainty_or_limitation"),
            )
        )

    # Step 4 evidence (18 records)
    s4_ev = json.loads((candidates_dir / "supported_classes_evidence_v1.json").read_text(encoding="utf-8"))
    for c in s4_ev["candidates"]:
        primary_id = c["source_id"]
        src = source_map.get(primary_id)
        records.append(
            EvidenceGovernanceRecord(
                evidence_id=c["candidate_id"],
                source_id=primary_id,
                secondary_source_ids=list(c.get("secondary_source_ids", [])),
                source_title=src.title if src else None,
                author_or_institution=src.author_or_institution if src else None,
                publication_date=c.get("publication_date"),
                url_or_doi=c.get("url_or_doi"),
                source_type=src.source_type if src else None,
                tomato_specific=src.tomato_specific if src else None,
                class_index=c["class_index"],
                class_name=c["class_name"],
                section_or_page=c.get("section_or_page"),
                evidence_category=c["evidence_category"],
                summary=c["summary"],
                approval_state="candidate",
                source_verification_status=src.source_verification_status if src else "unverified",
                full_source_inspection_status=src.full_source_inspection_status if src else "unknown",
                licensing_status=src.licensing_status if src else "unverified",
                safety_review_status="pending",
                human_review_status="pending",
                known_uncertainty=c.get("limitations"),
            )
        )

    return source_map, records


def run_governance_report(
    candidates_dir: Path,
    quarantine_manifest_path: Path,
    output_path: Path,
) -> Dict[str, object]:
    """Run read-only promotion-gate checks across all 29 candidate records."""
    source_map, records = load_all_candidate_sources_and_records(candidates_dir)

    quarantined_ids: Set[str] = set()
    if quarantine_manifest_path.is_file():
        q_man = json.loads(quarantine_manifest_path.read_text(encoding="utf-8"))
        for entry in q_man.get("entries", []):
            if not entry.get("is_safe"):
                quarantined_ids.add(entry["chunk_id"])

    seen_ids: Set[str] = set()
    results: List[PromotionCheckResult] = []
    by_class: Dict[str, List[Dict[str, object]]] = defaultdict(list)

    for rec in records:
        res = evaluate_promotion_gate(
            record=rec,
            source_map=source_map,
            seen_evidence_ids=seen_ids,
            quarantined_ids=quarantined_ids,
        )
        results.append(res)
        by_class[str(rec.class_index)].append(res.model_dump())

    totals = {
        "total_candidates": len(results),
        "structurally_valid_candidates": sum(1 for r in results if r.structural_valid),
        "eligible_for_human_review": sum(1 for r in results if r.eligible_for_human_review),
        "blocked_by_source_verification": sum(1 for r in results if not r.source_accessible_and_verified),
        "blocked_by_licensing": sum(1 for r in results if not r.licensing_cleared),
        "blocked_by_safety_or_provenance": sum(1 for r in results if (not r.safety_screen_passed or not r.structural_valid)),
        "metadata_safety_flagged": sum(1 for r in results if r.metadata_safety_flagged),
        "approved_for_production": sum(1 for r in results if r.eligible_for_production),
    }

    report = {
        "schema_version": "1.0.0",
        "report_name": "kisanai_phase4_step5_evidence_governance_report_v1",
        "read_only_validation": True,
        "quarantined_legacy_ids_loaded": len(quarantined_ids),
        "totals": totals,
        "by_class": {
            k: {
                "count": len(items),
                "structurally_valid": sum(1 for i in items if i["structural_valid"]),
                "eligible_for_human_review": sum(1 for i in items if i["eligible_for_human_review"]),
                "blocked_source_verification": sum(1 for i in items if not i["source_accessible_and_verified"]),
                "blocked_licensing": sum(1 for i in items if not i["licensing_cleared"]),
                "metadata_safety_flagged": sum(1 for i in items if i["metadata_safety_flagged"]),
                "approved_for_production": sum(1 for i in items if i["eligible_for_production"]),
                "records": items,
            }
            for k, items in sorted(by_class.items(), key=lambda kv: int(kv[0]))
        },
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only evidence provenance, licensing, and promotion-gate validator."
    )
    parser.add_argument(
        "--candidates-dir",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "candidates",
    )
    parser.add_argument(
        "--quarantine-manifest",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "quarantine_manifest_v2.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data" / "evaluation" / "results" / "evidence_governance_report_v1.json",
    )
    args = parser.parse_args()

    report = run_governance_report(
        candidates_dir=args.candidates_dir,
        quarantine_manifest_path=args.quarantine_manifest,
        output_path=args.output,
    )
    print("SAVED:", args.output)
    print("TOTALS:", json.dumps(report["totals"]))
    for cls_k, info in report["by_class"].items():
        print(
            f"  cls={cls_k}: n={info['count']} struct_ok={info['structurally_valid']} "
            f"human_elig={info['eligible_for_human_review']} blk_src={info['blocked_source_verification']} "
            f"blk_lic={info['blocked_licensing']} meta_flag={info['metadata_safety_flagged']} "
            f"prod_ok={info['approved_for_production']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
