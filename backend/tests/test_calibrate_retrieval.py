"""Unit tests for offline threshold calibration and OOD rejection rules (Step 4B)."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from calibrate_retrieval_thresholds import (  # noqa: E402
    RejectionRule,
    _selection_key,
    apply_rule_to_candidates,
    compute_detailed_metrics,
    evaluate_rule,
)
from evaluate_retrieval import BenchmarkQuery  # noqa: E402


def _cand(cid: str, sim: float) -> dict:
    return {"chunk_id": cid, "similarity_score": sim, "distance": round(1.0 - sim, 6)}


def test_strategy_a_global_similarity_gate() -> None:
    rule = RejectionRule(name="A_0.82", strategy="A", default_min_sim=0.82)
    cands = [_cand("c1", 0.85), _cand("c2", 0.83), _cand("c3", 0.79)]
    status, kept, margin, single = apply_rule_to_candidates(cands, "en", 1, rule, top_k=3)
    assert status == "sufficient"
    assert [h["chunk_id"] for h in kept] == ["c1", "c2"]
    assert margin == 0.02
    assert single is False

    status_low, kept_low, _, _ = apply_rule_to_candidates([_cand("c1", 0.81)], "en", 1, rule, top_k=3)
    assert status_low == "insufficient"
    assert kept_low == []


def test_strategy_b_language_specific_thresholds() -> None:
    rule = RejectionRule(
        name="B_lang",
        strategy="B",
        per_lang_min_sim={"en": 0.84, "hi": 0.80, "te": 0.79},
    )
    cands = [_cand("c1", 0.81), _cand("c2", 0.78)]
    assert apply_rule_to_candidates(cands, "en", 1, rule, top_k=3)[0] == "insufficient"
    assert apply_rule_to_candidates(cands, "hi", 1, rule, top_k=3)[0] == "sufficient"
    assert apply_rule_to_candidates(cands, "te", 1, rule, top_k=3)[0] == "sufficient"


def test_strategy_c_margin_and_missing_candidates() -> None:
    rule_reject_single = RejectionRule(
        name="C_strict",
        strategy="C",
        default_min_sim=0.35,
        default_min_margin=0.01,
        single_candidate_accept=False,
    )
    rule_accept_single = RejectionRule(
        name="C_lenient",
        strategy="C",
        default_min_sim=0.35,
        default_min_margin=0.01,
        single_candidate_accept=True,
    )
    # Empty candidates -> insufficient.
    assert apply_rule_to_candidates([], "en", 1, rule_reject_single, top_k=3)[0] == "insufficient"

    # Single candidate -> margin is None, governed by single_candidate_accept.
    s1, _, m1, single1 = apply_rule_to_candidates([_cand("c1", 0.85)], "en", 1, rule_reject_single, top_k=3)
    assert (s1, m1, single1) == ("insufficient", None, True)
    s2, k2, m2, single2 = apply_rule_to_candidates([_cand("c1", 0.85)], "en", 1, rule_accept_single, top_k=3)
    assert (s2, len(k2), m2, single2) == ("sufficient", 1, None, True)

    # Narrow margin rejected, wide margin accepted.
    assert apply_rule_to_candidates([_cand("c1", 0.850), _cand("c2", 0.845)], "en", 1, rule_reject_single, top_k=3)[0] == "insufficient"
    assert apply_rule_to_candidates([_cand("c1", 0.860), _cand("c2", 0.840)], "en", 1, rule_reject_single, top_k=3)[0] == "sufficient"


def test_strategy_d_combined_sim_and_margin() -> None:
    rule = RejectionRule(
        name="D_combo",
        strategy="D",
        default_min_sim=0.80,
        default_min_margin=0.008,
        single_candidate_accept=False,
    )
    # High sim, narrow margin -> reject.
    assert apply_rule_to_candidates([_cand("c1", 0.85), _cand("c2", 0.848)], "en", 1, rule, top_k=3)[0] == "insufficient"
    # Wide margin, low sim -> reject.
    assert apply_rule_to_candidates([_cand("c1", 0.79), _cand("c2", 0.70)], "en", 1, rule, top_k=3)[0] == "insufficient"
    # Both satisfied -> accept.
    assert apply_rule_to_candidates([_cand("c1", 0.85), _cand("c2", 0.83)], "en", 1, rule, top_k=3)[0] == "sufficient"


def test_strategy_e_blocks_unsupported_classes_even_with_high_similarity() -> None:
    rule = RejectionRule(
        name="E_gate",
        strategy="E",
        default_min_sim=0.35,
        enforce_supported_classes=True,
    )
    high_cands = [_cand("c1", 0.99), _cand("c2", 0.95)]
    for cls_idx in (3, 6, 9):
        status, kept, _, _ = apply_rule_to_candidates(high_cands, "en", cls_idx, rule, top_k=3)
        assert status == "insufficient"
        assert kept == []
    # Supported class passes.
    assert apply_rule_to_candidates(high_cands, "en", 1, rule, top_k=3)[0] == "sufficient"


def test_detailed_metrics_separation_and_topk_5() -> None:
    records = [
        {
            "domain": "in_domain",
            "expected_status": "sufficient",
            "expected_relevant_chunk_ids": ["a", "b"],
            "actual_status": "sufficient",
            "returned_chunk_ids": ["a", "x", "y", "b", "z"],
            "had_single_candidate": False,
        },
        {
            "domain": "in_domain",
            "expected_status": "insufficient",
            "expected_relevant_chunk_ids": [],
            "actual_status": "insufficient",
            "returned_chunk_ids": [],
            "had_single_candidate": False,
        },
        {
            "domain": "cloud_kubernetes",
            "expected_status": "insufficient",
            "expected_relevant_chunk_ids": [],
            "actual_status": "sufficient",
            "returned_chunk_ids": ["x"],
            "had_single_candidate": False,
        },
    ]
    m = compute_detailed_metrics(records, top_k=5)
    # Unsupported class is NOT counted in supported_false_rejections.
    assert m["counts"]["supported_in_domain"] == 1
    assert m["counts"]["unsupported_classes"] == 1
    assert m["counts"]["ood"] == 1
    assert m["acceptance_metrics"]["supported_false_rejection_rate"] == 0.0
    assert m["acceptance_metrics"]["unsupported_insufficient_correctness"] == 1.0
    assert m["acceptance_metrics"]["ood_false_acceptance_rate"] == 1.0
    # Ranking metrics distinguish k=3 vs k=5.
    assert m["ranking_metrics"]["recall_at_3"] == 0.5
    assert m["ranking_metrics"]["recall_at_5"] == 1.0
    assert m["ranking_metrics"]["precision_at_3"] == round(1 / 3, 4)
    assert m["ranking_metrics"]["precision_at_5"] == round(2 / 5, 4)
    assert m["ranking_metrics"]["mrr_at_3"] == 1.0
    assert m["ranking_metrics"]["mrr_at_5"] == 1.0


def test_evaluate_rule_deterministic_and_selection_key_order() -> None:
    queries = [
        BenchmarkQuery(
            query_id="q_sup_1",
            language="en",
            query="Early blight spots",
            expected_class_index=1,
            expected_status="sufficient",
            expected_relevant_chunk_ids=["c1"],
            expected_source_pages=["src:page 1"],
            domain="in_domain",
        ),
        BenchmarkQuery(
            query_id="q_ood_1",
            language="en",
            query="Kubernetes ingress TLS",
            expected_class_index=None,
            expected_status="insufficient",
            expected_relevant_chunk_ids=[],
            expected_source_pages=[],
            domain="cloud_kubernetes",
            is_hard_negative=False,
        ),
    ]
    cands = {
        "q_sup_1": [_cand("c1", 0.88), _cand("c2", 0.82)],
        "q_ood_1": [_cand("c9", 0.79), _cand("c8", 0.789)],
    }
    rule = RejectionRule(name="test_d", strategy="D", default_min_sim=0.80, default_min_margin=0.01)
    r1 = evaluate_rule(queries, cands, rule, top_k=3, include_domains=True)
    r2 = evaluate_rule(queries, cands, rule, top_k=3, include_domains=True)
    assert r1 == r2
    assert r1["overall"]["acceptance_metrics"]["supported_false_rejection_rate"] == 0.0
    assert r1["overall"]["acceptance_metrics"]["ood_false_acceptance_rate"] == 0.0
    assert r1["by_ood_domain"]["cloud_kubernetes"]["n"] == 1

    # Lower (FA+FR) beats higher; tie breaks on lower FA.
    k_better = {"acceptance_metrics": {"ood_false_acceptance_rate": 0.0, "supported_false_rejection_rate": 0.2}}
    k_worse = {"acceptance_metrics": {"ood_false_acceptance_rate": 0.2, "supported_false_rejection_rate": 0.0}}
    assert _selection_key(k_better, 0.8) < _selection_key(k_worse, 0.8)
