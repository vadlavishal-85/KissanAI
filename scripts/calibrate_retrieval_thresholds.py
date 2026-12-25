"""Offline threshold calibration and OOD rejection evaluation for KisanAI (read-only).

Strictly separates:
- Calibration split (78 queries): grid sweeps and rule selection ONLY.
- Held-out split (48 queries): single frozen evaluation, NEVER used for tuning.

Compares Strategies A-E across both `top_k=3` (evaluator default) and `top_k=5`
(production default), reporting retrieval-ranking metrics separately from
evidence-acceptance metrics. Does NOT modify production config or ChromaDB.
"""

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
for _p in (str(BACKEND_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.core.config import settings  # noqa: E402
from app.schemas.knowledge import KnowledgeChunk  # noqa: E402
from app.services.embedding_service import EmbeddingService  # noqa: E402
from app.services.knowledge_base import load_chunks_jsonl  # noqa: E402
from app.services.retrieval_service import cosine_distance_to_similarity  # noqa: E402
from app.services.vector_store import ChromaVectorStore  # noqa: E402
from evaluate_retrieval import (  # noqa: E402
    BenchmarkQuery,
    load_benchmark,
    load_benchmark_split,
)

SUPPORTED_CURATED_CLASSES = frozenset({0, 1, 2, 4, 5, 7, 8})
UNSUPPORTED_CLASSES = frozenset({3, 6, 9})

GLOBAL_SIM_CANDIDATES: Tuple[float, ...] = (
    0.35,
    0.50,
    0.60,
    0.70,
    0.75,
    0.76,
    0.77,
    0.78,
    0.79,
    0.80,
    0.81,
    0.82,
    0.83,
    0.84,
    0.85,
    0.86,
    0.87,
)
MARGIN_CANDIDATES: Tuple[float, ...] = (
    0.002,
    0.004,
    0.005,
    0.006,
    0.008,
    0.010,
    0.012,
    0.015,
    0.020,
)
LANGS: Tuple[str, ...] = ("en", "hi", "te")


@dataclass(frozen=True)
class RejectionRule:
    """Explicit, frozen evidence-acceptance rule."""

    name: str
    strategy: str
    default_min_sim: float = 0.35
    per_lang_min_sim: Optional[Dict[str, float]] = None
    default_min_margin: Optional[float] = None
    per_lang_min_margin: Optional[Dict[str, float]] = None
    enforce_supported_classes: bool = False
    single_candidate_accept: bool = False  # margin=None when only 1 eligible candidate

    def min_sim_for(self, lang: str) -> float:
        if self.per_lang_min_sim and lang in self.per_lang_min_sim:
            return self.per_lang_min_sim[lang]
        return self.default_min_sim

    def min_margin_for(self, lang: str) -> Optional[float]:
        if self.per_lang_min_margin and lang in self.per_lang_min_margin:
            return self.per_lang_min_margin[lang]
        return self.default_min_margin


def apply_rule_to_candidates(
    candidates: Sequence[Dict[str, Any]],
    language: str,
    class_index: Optional[int],
    rule: RejectionRule,
    top_k: int,
) -> Tuple[str, List[Dict[str, Any]], Optional[float], bool]:
    """Apply a frozen rejection rule to sorted eligible candidates.

    Returns: (actual_status, returned_hits, top1_top2_margin, had_single_candidate)
    """
    if rule.enforce_supported_classes and class_index is not None:
        if class_index not in SUPPORTED_CURATED_CLASSES:
            return "insufficient", [], None, False

    if not candidates:
        return "insufficient", [], None, False

    sim_thresh = rule.min_sim_for(language)
    min_margin = rule.min_margin_for(language)

    top1_sim = float(candidates[0]["similarity_score"])
    had_single = len(candidates) == 1
    margin = (
        round(top1_sim - float(candidates[1]["similarity_score"]), 6)
        if len(candidates) >= 2
        else None
    )

    # Gate 1: top-1 similarity threshold.
    if top1_sim < sim_thresh:
        return "insufficient", [], margin, had_single

    # Gate 2: optional top-1 vs top-2 margin check.
    if min_margin is not None:
        if margin is None:
            if not rule.single_candidate_accept:
                return "insufficient", [], None, True
        elif margin < min_margin:
            return "insufficient", [], margin, False

    kept = [c for c in candidates if float(c["similarity_score"]) >= sim_thresh][:top_k]
    if not kept:
        return "insufficient", [], margin, had_single
    return "sufficient", kept, margin, had_single


def compute_detailed_metrics(
    records: Sequence[Dict[str, Any]],
    top_k: int,
) -> Dict[str, Any]:
    """Compute acceptance metrics separately from ranking metrics."""
    supported = [r for r in records if r["expected_status"] == "sufficient"]
    unsupported = [
        r for r in records if r["domain"] == "in_domain" and r["expected_status"] == "insufficient"
    ]
    ood = [r for r in records if r["domain"] != "in_domain"]

    def _ranking_at(k: int) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        if not supported:
            return None, None, None
        ps, rs, mrrs = [], [], []
        for r in supported:
            exp = set(r["expected_relevant_chunk_ids"])
            ret = list(r["returned_chunk_ids"][:k])
            hits = sum(1 for cid in ret if cid in exp)
            ps.append(hits / float(k))
            rs.append(hits / float(len(exp)) if exp else 0.0)
            rr = 0.0
            for rank, cid in enumerate(ret, start=1):
                if cid in exp:
                    rr = 1.0 / float(rank)
                    break
            mrrs.append(rr)
        return (
            round(sum(ps) / len(ps), 4),
            round(sum(rs) / len(rs), 4),
            round(sum(mrrs) / len(mrrs), 4),
        )

    p3, r3, mrr3 = _ranking_at(3)
    p5, r5, mrr5 = _ranking_at(5) if top_k >= 5 else (None, None, None)

    fr_count = sum(1 for r in supported if r["actual_status"] == "insufficient")
    ood_fa_count = sum(1 for r in ood if r["actual_status"] == "sufficient")
    unsup_ok = sum(1 for r in unsupported if r["actual_status"] == "insufficient")

    return {
        "counts": {
            "total": len(records),
            "supported_in_domain": len(supported),
            "unsupported_classes": len(unsupported),
            "ood": len(ood),
            "single_candidate_events": sum(1 for r in records if r.get("had_single_candidate")),
        },
        "acceptance_metrics": {
            "supported_false_rejection_rate": (
                round(fr_count / len(supported), 4) if supported else None
            ),
            "supported_false_rejections": fr_count,
            "ood_false_acceptance_rate": (
                round(ood_fa_count / len(ood), 4) if ood else None
            ),
            "ood_false_acceptances": ood_fa_count,
            "unsupported_insufficient_correctness": (
                round(unsup_ok / len(unsupported), 4) if unsupported else None
            ),
            "unsupported_correct": unsup_ok,
        },
        "ranking_metrics": {
            "precision_at_3": p3,
            "recall_at_3": r3,
            "mrr_at_3": mrr3,
            "precision_at_5": p5,
            "recall_at_5": r5,
            "mrr_at_5": mrr5,
        },
    }


def evaluate_rule(
    queries: Sequence[BenchmarkQuery],
    candidates_by_qid: Dict[str, List[Dict[str, Any]]],
    rule: RejectionRule,
    top_k: int,
    include_domains: bool = False,
) -> Dict[str, Any]:
    """Evaluate a frozen rule over a subset of queries."""
    records: List[Dict[str, Any]] = []
    for q in queries:
        cands = candidates_by_qid[q.query_id]
        status, kept, margin, single = apply_rule_to_candidates(
            candidates=cands,
            language=q.language,
            class_index=q.expected_class_index,
            rule=rule,
            top_k=top_k,
        )
        records.append(
            {
                "query_id": q.query_id,
                "language": q.language,
                "domain": q.domain,
                "is_hard_negative": q.is_hard_negative,
                "expected_class_index": q.expected_class_index,
                "expected_status": q.expected_status,
                "expected_relevant_chunk_ids": list(q.expected_relevant_chunk_ids),
                "actual_status": status,
                "returned_chunk_ids": [h["chunk_id"] for h in kept],
                "top1_sim": cands[0]["similarity_score"] if cands else None,
                "margin": margin,
                "had_single_candidate": single,
            }
        )

    out: Dict[str, Any] = {
        "rule": asdict(rule),
        "top_k": top_k,
        "overall": compute_detailed_metrics(records, top_k=top_k),
        "by_language": {
            lang: compute_detailed_metrics([r for r in records if r["language"] == lang], top_k=top_k)
            for lang in LANGS
        },
    }
    if include_domains:
        ood_by_dom: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in records:
            if r["domain"] != "in_domain":
                ood_by_dom[r["domain"]].append(r)
        out["by_ood_domain"] = {
            dom: {
                "n": len(items),
                "false_acceptances": sum(1 for x in items if x["actual_status"] == "sufficient"),
                "false_acceptance_rate": round(
                    sum(1 for x in items if x["actual_status"] == "sufficient") / len(items), 4
                ),
            }
            for dom, items in sorted(ood_by_dom.items())
        }
        hard_negs = [r for r in records if r["is_hard_negative"]]
        std_oods = [r for r in records if r["domain"] != "in_domain" and not r["is_hard_negative"]]
        out["ood_difficulty"] = {
            "standard": {
                "n": len(std_oods),
                "false_acceptances": sum(1 for x in std_oods if x["actual_status"] == "sufficient"),
                "false_acceptance_rate": (
                    round(sum(1 for x in std_oods if x["actual_status"] == "sufficient") / len(std_oods), 4)
                    if std_oods
                    else None
                ),
            },
            "hard_negative": {
                "n": len(hard_negs),
                "false_acceptances": sum(1 for x in hard_negs if x["actual_status"] == "sufficient"),
                "false_acceptance_rate": (
                    round(sum(1 for x in hard_negs if x["actual_status"] == "sufficient") / len(hard_negs), 4)
                    if hard_negs
                    else None
                ),
            },
        }
        unsup_by_cls: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in records:
            if r["domain"] == "in_domain" and r["expected_status"] == "insufficient":
                unsup_by_cls[str(r["expected_class_index"])].append(r)
        out["by_unsupported_class"] = {
            cls_k: {
                "n": len(items),
                "correct": sum(1 for x in items if x["actual_status"] == "insufficient"),
                "correctness": round(
                    sum(1 for x in items if x["actual_status"] == "insufficient") / len(items), 4
                ),
            }
            for cls_k, items in sorted(unsup_by_cls.items())
        }
        out["failed_queries"] = [
            {
                "query_id": r["query_id"],
                "language": r["language"],
                "domain": r["domain"],
                "expected_status": r["expected_status"],
                "actual_status": r["actual_status"],
                "top1_sim": r["top1_sim"],
                "margin": r["margin"],
            }
            for r in records
            if r["actual_status"] != r["expected_status"]
        ]
    return out


def _selection_key(metrics: Dict[str, Any], param_tie: float) -> Tuple[float, float, float, float]:
    """Deterministic calibration selection key: minimize (OOD_FA + FR), tie-break OOD_FA, FR, param."""
    acc = metrics["acceptance_metrics"]
    fa = acc["ood_false_acceptance_rate"] if acc["ood_false_acceptance_rate"] is not None else 1.0
    fr = (
        acc["supported_false_rejection_rate"]
        if acc["supported_false_rejection_rate"] is not None
        else 1.0
    )
    return (round(fa + fr, 6), round(fa, 6), round(fr, 6), round(param_tie, 6))


def _fetch_all_candidates(
    queries: Sequence[BenchmarkQuery],
    embeddings: Sequence[List[float]],
    store: ChromaVectorStore,
    curated_map: Dict[str, KnowledgeChunk],
    total_index_count: int,
    mode: str,
) -> Dict[str, List[Dict[str, Any]]]:
    """Retrieve full sorted eligible candidate lists without modifying ChromaDB."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for q, emb in zip(queries, embeddings):
        if mode == "baseline_128":
            hits = store.query(
                query_embedding=emb,
                top_k=total_index_count,
                class_index=q.expected_class_index,
            )
            cands = [
                {
                    "chunk_id": h.chunk_id,
                    "similarity_score": cosine_distance_to_similarity(h.distance),
                    "distance": round(h.distance, 6),
                }
                for h in hits
            ]
        elif mode == "curated_18_allowlist":
            hits = store.query(
                query_embedding=emb,
                top_k=total_index_count,
                class_index=None,
            )
            cands = []
            for h in hits:
                cur = curated_map.get(h.chunk_id)
                if cur is None:
                    continue
                if q.expected_class_index is not None and q.expected_class_index not in cur.class_indices:
                    continue
                cands.append(
                    {
                        "chunk_id": h.chunk_id,
                        "similarity_score": cosine_distance_to_similarity(h.distance),
                        "distance": round(h.distance, 6),
                    }
                )
        else:
            raise ValueError(f"Unknown mode: {mode}")
        cands.sort(key=lambda x: x["similarity_score"], reverse=True)
        out[q.query_id] = cands
    return out


def run_calibration(
    benchmark_path: Path,
    split_path: Path,
    curated_path: Path,
    output_path: Path,
    persist_dir: Optional[Path] = None,
    collection_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Run full calibration-only sweep, freeze candidate rules, evaluate once on held-out."""
    bench = load_benchmark(benchmark_path)
    split = load_benchmark_split(split_path)
    curated_chunks = load_chunks_jsonl(curated_path)
    curated_map = {c.chunk_id: c for c in curated_chunks}

    q_map = {q.query_id: q for q in bench.queries}
    cal_queries = [q_map[i] for i in split.calibration_query_ids]
    ho_queries = [q_map[i] for i in split.held_out_query_ids]

    embedder = EmbeddingService()
    store = ChromaVectorStore(persist_dir=persist_dir, collection_name=collection_name)
    try:
        count_before = store.count()
        if count_before == 0:
            raise RuntimeError("ChromaDB collection is empty.")

        all_queries = list(bench.queries)
        embeddings = [embedder.embed_query(q.query) for q in all_queries]

        curated_cands = _fetch_all_candidates(
            all_queries, embeddings, store, curated_map, count_before, mode="curated_18_allowlist"
        )
        baseline_cands = _fetch_all_candidates(
            all_queries, embeddings, store, curated_map, count_before, mode="baseline_128"
        )

        count_after = store.count()
        assert count_before == count_after, f"ChromaDB count changed: {count_before} -> {count_after}"

        # --- CALIBRATION-ONLY SWEEPS (NEVER TOUCHES ho_queries!) ---
        # Strategy A: global minimum-similarity sweep.
        sweep_a = []
        best_a: Optional[Tuple[Tuple[float, float, float, float], float]] = None
        for t in GLOBAL_SIM_CANDIDATES:
            rule = RejectionRule(name=f"A_global_sim_{t:.2f}", strategy="A_global_sim", default_min_sim=t)
            ev = evaluate_rule(cal_queries, curated_cands, rule, top_k=3)
            sweep_a.append(ev)
            key = _selection_key(ev["overall"], t)
            if best_a is None or key < best_a[0]:
                best_a = (key, t)
        assert best_a is not None
        best_global_sim = best_a[1]

        # Strategy B: per-language minimum-similarity sweep (calibration only).
        best_lang_sim: Dict[str, float] = {}
        sweep_b_by_lang: Dict[str, List[Dict[str, Any]]] = {}
        for lang in LANGS:
            lang_cal = [q for q in cal_queries if q.language == lang]
            best_l: Optional[Tuple[Tuple[float, float, float, float], float]] = None
            rows: List[Dict[str, Any]] = []
            for t in GLOBAL_SIM_CANDIDATES:
                rule = RejectionRule(name=f"B_{lang}_sim_{t:.2f}", strategy="B_lang_sim", default_min_sim=t)
                ev = evaluate_rule(lang_cal, curated_cands, rule, top_k=3)
                rows.append({"threshold": t, "metrics": ev["overall"]})
                key = _selection_key(ev["overall"], t)
                if best_l is None or key < best_l[0]:
                    best_l = (key, t)
            assert best_l is not None
            best_lang_sim[lang] = best_l[1]
            sweep_b_by_lang[lang] = rows

        # Strategy C: top-1 vs top-2 margin sweep (sim floor = current production 0.35).
        sweep_c = []
        best_c: Optional[Tuple[Tuple[float, float, float, float], float]] = None
        for m in MARGIN_CANDIDATES:
            rule = RejectionRule(
                name=f"C_margin_{m:.3f}",
                strategy="C_margin_only",
                default_min_sim=0.35,
                default_min_margin=m,
                single_candidate_accept=False,
            )
            ev = evaluate_rule(cal_queries, curated_cands, rule, top_k=3)
            sweep_c.append(ev)
            key = _selection_key(ev["overall"], m)
            if best_c is None or key < best_c[0]:
                best_c = (key, m)
        assert best_c is not None
        best_margin = best_c[1]

        # Strategy D1: global similarity + margin AND gate (calibration only).
        sweep_d_global = []
        best_d1: Optional[Tuple[Tuple[float, float, float, float], float, float]] = None
        for t in (0.70, 0.75, 0.77, 0.78, 0.79, 0.80, 0.81, 0.82, 0.83, 0.84):
            for m in (0.002, 0.004, 0.005, 0.006, 0.008, 0.010):
                rule = RejectionRule(
                    name=f"D1_sim_{t:.2f}_margin_{m:.3f}",
                    strategy="D_combined_global",
                    default_min_sim=t,
                    default_min_margin=m,
                    single_candidate_accept=False,
                )
                ev = evaluate_rule(cal_queries, curated_cands, rule, top_k=3)
                sweep_d_global.append(ev)
                key = _selection_key(ev["overall"], t + m)
                if best_d1 is None or key < best_d1[0]:
                    best_d1 = (key, t, m)
        assert best_d1 is not None
        best_d1_sim, best_d1_margin = best_d1[1], best_d1[2]

        # Strategy D2: per-language similarity + margin AND gate (calibration only).
        best_d2_sim: Dict[str, float] = {}
        best_d2_margin: Dict[str, float] = {}
        for lang in LANGS:
            lang_cal = [q for q in cal_queries if q.language == lang]
            best_l2: Optional[Tuple[Tuple[float, float, float, float], float, float]] = None
            for t in (0.70, 0.75, 0.77, 0.78, 0.79, 0.80, 0.81, 0.82, 0.83, 0.84):
                for m in (0.002, 0.004, 0.005, 0.006, 0.008, 0.010, 0.012):
                    rule = RejectionRule(
                        name=f"D2_{lang}_{t:.2f}_{m:.3f}",
                        strategy="D_combined_lang",
                        default_min_sim=t,
                        default_min_margin=m,
                        single_candidate_accept=False,
                    )
                    ev = evaluate_rule(lang_cal, curated_cands, rule, top_k=3)
                    key = _selection_key(ev["overall"], t + m)
                    if best_l2 is None or key < best_l2[0]:
                        best_l2 = (key, t, m)
            assert best_l2 is not None
            best_d2_sim[lang] = best_l2[1]
            best_d2_margin[lang] = best_l2[2]

        # --- FREEZE SELECTED RULES (NO FURTHER TUNING AFTER THIS LINE) ---
        frozen_rules: List[RejectionRule] = [
            RejectionRule(
                name="A_prod_0.35",
                strategy="A_global_sim_production",
                default_min_sim=0.35,
            ),
            RejectionRule(
                name=f"A_tuned_global_{best_global_sim:.2f}",
                strategy="A_global_sim_calibrated",
                default_min_sim=best_global_sim,
            ),
            RejectionRule(
                name="B_lang_specific_sim",
                strategy="B_lang_sim_calibrated",
                per_lang_min_sim=best_lang_sim,
            ),
            RejectionRule(
                name=f"C_margin_only_{best_margin:.3f}",
                strategy="C_margin_only_calibrated",
                default_min_sim=0.35,
                default_min_margin=best_margin,
                single_candidate_accept=False,
            ),
            RejectionRule(
                name=f"D1_global_sim_{best_d1_sim:.2f}_margin_{best_d1_margin:.3f}",
                strategy="D_combined_global_calibrated",
                default_min_sim=best_d1_sim,
                default_min_margin=best_d1_margin,
                single_candidate_accept=False,
            ),
            RejectionRule(
                name="D2_lang_sim_and_margin",
                strategy="D_combined_lang_calibrated",
                per_lang_min_sim=best_d2_sim,
                per_lang_min_margin=best_d2_margin,
                single_candidate_accept=False,
            ),
            RejectionRule(
                name="E_supported_classes_plus_global_0.35",
                strategy="E_supported_class_gate_baseline",
                default_min_sim=0.35,
                enforce_supported_classes=True,
            ),
            RejectionRule(
                name=f"E_supported_classes_plus_D1_{best_d1_sim:.2f}_{best_d1_margin:.3f}",
                strategy="E_supported_class_gate_plus_D1",
                default_min_sim=best_d1_sim,
                default_min_margin=best_d1_margin,
                enforce_supported_classes=True,
                single_candidate_accept=False,
            ),
        ]

        # Single frozen evaluation on BOTH calibration and held_out for top_k=3 and top_k=5.
        frozen_results: Dict[str, Any] = {}
        for k in (3, 5):
            k_key = f"top_k_{k}"
            frozen_results[k_key] = {
                "calibration": [
                    evaluate_rule(cal_queries, curated_cands, r, top_k=k, include_domains=True)
                    for r in frozen_rules
                ],
                "held_out": [
                    evaluate_rule(ho_queries, curated_cands, r, top_k=k, include_domains=True)
                    for r in frozen_rules
                ],
                "baseline_128_reference_held_out": [
                    evaluate_rule(
                        ho_queries,
                        baseline_cands,
                        RejectionRule(
                            name="baseline_128_prod_0.35",
                            strategy="A_global_sim_production",
                            default_min_sim=0.35,
                        ),
                        top_k=k,
                        include_domains=True,
                    ),
                    evaluate_rule(
                        ho_queries,
                        baseline_cands,
                        RejectionRule(
                            name="baseline_128_E_supported_0.35",
                            strategy="E_supported_class_gate_baseline",
                            default_min_sim=0.35,
                            enforce_supported_classes=True,
                        ),
                        top_k=k,
                        include_domains=True,
                    ),
                ],
            }

        report: Dict[str, Any] = {
            "benchmark_name": bench.benchmark_name,
            "split_seed": split.split_seed,
            "config": {
                "embedding_model": embedder.model_name,
                "embedding_device": embedder.device,
                "collection_name": store.collection_name,
                "distance_metric": store.distance_metric,
                "production_min_similarity": settings.RETRIEVAL_MIN_SIMILARITY,
                "production_top_k": settings.RETRIEVAL_TOP_K,
                "production_max_top_k": settings.RETRIEVAL_MAX_TOP_K,
                "curated_chunk_count": len(curated_map),
                "chromadb_count_before": count_before,
                "chromadb_count_after": count_after,
            },
            "selection_objective": (
                "Calibration-only (n=78) minimization of (OOD_FA + FR), tie-breaking on "
                "lower OOD_FA, then lower FR, then smaller parameter magnitude."
            ),
            "calibration_sweeps": {
                "strategy_a_global_sim": [
                    {"threshold": r["rule"]["default_min_sim"], "overall": r["overall"], "by_language": r["by_language"]}
                    for r in sweep_a
                ],
                "strategy_b_lang_sim": sweep_b_by_lang,
                "strategy_c_margin_only": [
                    {"min_margin": r["rule"]["default_min_margin"], "overall": r["overall"], "by_language": r["by_language"]}
                    for r in sweep_c
                ],
                "strategy_d1_selected": {"min_sim": best_d1_sim, "min_margin": best_d1_margin},
                "strategy_d2_selected": {"per_lang_min_sim": best_d2_sim, "per_lang_min_margin": best_d2_margin},
            },
            "frozen_rules": [asdict(r) for r in frozen_rules],
            "frozen_evaluations": frozen_results,
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return report
    finally:
        store.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline threshold calibration and OOD rejection evaluation (read-only)."
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=PROJECT_ROOT / "data" / "evaluation" / "retrieval_benchmark.json",
    )
    parser.add_argument(
        "--split",
        type=Path,
        default=PROJECT_ROOT / "data" / "evaluation" / "retrieval_benchmark_splits.json",
    )
    parser.add_argument(
        "--curated",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_curated.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data" / "evaluation" / "results" / "threshold_calibration_report.json",
    )
    args = parser.parse_args()

    report = run_calibration(
        benchmark_path=args.benchmark,
        split_path=args.split,
        curated_path=args.curated,
        output_path=args.output,
    )
    print(f"Calibration report saved to {args.output}")
    print(
        f"ChromaDB count before={report['config']['chromadb_count_before']} | "
        f"after={report['config']['chromadb_count_after']}"
    )
    for k_key in ("top_k_3", "top_k_5"):
        print(f"\n================ {k_key} ================")
        for split_name in ("calibration", "held_out"):
            print(f"--- {split_name} ---")
            for ev in report["frozen_evaluations"][k_key][split_name]:
                acc = ev["overall"]["acceptance_metrics"]
                rk = ev["overall"]["ranking_metrics"]
                print(
                    f"  {ev['rule']['name']:44s} | "
                    f"OOD_FA={acc['ood_false_acceptance_rate']:.4f} ({acc['ood_false_acceptances']}/{ev['overall']['counts']['ood']}) | "
                    f"FR={acc['supported_false_rejection_rate']:.4f} ({acc['supported_false_rejections']}/{ev['overall']['counts']['supported_in_domain']}) | "
                    f"UNSUP={acc['unsupported_insufficient_correctness']:.4f} | "
                    f"P@3={rk['precision_at_3']:.4f} R@3={rk['recall_at_3']:.4f} MRR@3={rk['mrr_at_3']:.4f}"
                    + (
                        f" | P@5={rk['precision_at_5']:.4f} R@5={rk['recall_at_5']:.4f} MRR@5={rk['mrr_at_5']:.4f}"
                        if rk["precision_at_5"] is not None
                        else ""
                    )
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
