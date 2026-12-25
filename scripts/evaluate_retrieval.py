"""Reproducible multilingual retrieval benchmark evaluator (strictly read-only on ChromaDB).

Compares:
1. `baseline_128`: existing 128-chunk ChromaDB index with its stored metadata.
2. `curated_18_allowlist`: same existing embeddings & cosine scores, filtered strictly to the
   18 approved curated chunk IDs and curated class_indices (fetching all candidates first so
   top-k is never truncated by non-curated rows).

Does NOT rebuild, modify, or write to ChromaDB. Does NOT download models.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.models.efficientnet_classifier import CLASS_NAMES  # noqa: E402
from app.schemas.knowledge import KnowledgeChunk  # noqa: E402
from app.services.embedding_service import EmbeddingService  # noqa: E402
from app.services.knowledge_base import load_chunks_jsonl  # noqa: E402
from app.services.retrieval_service import cosine_distance_to_similarity  # noqa: E402
from app.services.vector_store import ChromaVectorStore  # noqa: E402


OOD_DOMAINS: Tuple[str, ...] = (
    "cloud_kubernetes",
    "programming_software",
    "databases_data",
    "mathematics_statistics",
    "networking_cybersecurity",
    "operating_systems",
    "science_physics",
)
VALID_DOMAINS: Tuple[str, ...] = ("in_domain",) + OOD_DOMAINS


class BenchmarkQuery(BaseModel):
    """Single validated benchmark evaluation query."""

    model_config = ConfigDict(extra="forbid")

    query_id: str = Field(..., min_length=3)
    language: Literal["en", "hi", "te"]
    query: str = Field(..., min_length=3)
    expected_class_index: Optional[int] = Field(default=None, ge=0, le=len(CLASS_NAMES) - 1)
    expected_status: Literal["sufficient", "insufficient"]
    expected_relevant_chunk_ids: List[str] = Field(default_factory=list)
    expected_source_pages: List[str] = Field(default_factory=list)
    domain: str
    is_hard_negative: bool = False

    @property
    def is_ood(self) -> bool:
        return self.domain != "in_domain"

    @model_validator(mode="after")
    def check_consistency(self) -> "BenchmarkQuery":
        if self.domain not in VALID_DOMAINS:
            raise ValueError(
                f"Query '{self.query_id}' has invalid domain '{self.domain}'. "
                f"Allowed: {VALID_DOMAINS}."
            )
        if self.is_ood:
            if self.expected_class_index is not None:
                raise ValueError(f"OOD query '{self.query_id}' must have expected_class_index=null.")
            if self.expected_status != "insufficient" or self.expected_relevant_chunk_ids:
                raise ValueError(
                    f"OOD query '{self.query_id}' must expect insufficient with no chunk IDs."
                )
        elif self.is_hard_negative:
            raise ValueError(
                f"In-domain query '{self.query_id}' cannot be marked is_hard_negative=true."
            )
        if self.expected_status == "insufficient":
            if self.expected_relevant_chunk_ids or self.expected_source_pages:
                raise ValueError(
                    f"Insufficient query '{self.query_id}' must have empty relevance labels."
                )
        if self.expected_status == "sufficient" and not self.expected_relevant_chunk_ids:
            raise ValueError(
                f"Sufficient query '{self.query_id}' must list at least one expected chunk ID."
            )
        if len(self.expected_relevant_chunk_ids) != len(set(self.expected_relevant_chunk_ids)):
            raise ValueError(f"Duplicate chunk IDs in query '{self.query_id}'.")
        return self


class RetrievalBenchmark(BaseModel):
    """Validated collection of multilingual retrieval evaluation queries."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.1.0"
    benchmark_name: str
    notes: str = ""
    queries: List[BenchmarkQuery]

    @model_validator(mode="after")
    def check_unique_query_ids(self) -> "RetrievalBenchmark":
        seen: set[str] = set()
        for q in self.queries:
            if q.query_id in seen:
                raise ValueError(f"Duplicate query_id: '{q.query_id}'.")
            seen.add(q.query_id)
        return self


class BenchmarkSplit(BaseModel):
    """Deterministic calibration vs held-out split assignment."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0.0"
    benchmark_name: str
    split_seed: int
    methodology: str
    rationale: str
    limitations: str
    calibration_topic_groups: List[str]
    held_out_topic_groups: List[str]
    calibration_query_ids: List[str]
    held_out_query_ids: List[str]

    @model_validator(mode="after")
    def check_disjoint(self) -> "BenchmarkSplit":
        cal_set = set(self.calibration_query_ids)
        ho_set = set(self.held_out_query_ids)
        if len(cal_set) != len(self.calibration_query_ids):
            raise ValueError("Duplicate query_id in calibration_query_ids.")
        if len(ho_set) != len(self.held_out_query_ids):
            raise ValueError("Duplicate query_id in held_out_query_ids.")
        overlap = cal_set & ho_set
        if overlap:
            raise ValueError(f"Query IDs leaked across splits: {sorted(overlap)}.")
        tg_overlap = set(self.calibration_topic_groups) & set(self.held_out_topic_groups)
        if tg_overlap:
            raise ValueError(f"Topic groups leaked across splits: {sorted(tg_overlap)}.")
        return self


def load_benchmark(benchmark_path: Path) -> RetrievalBenchmark:
    """Load and Pydantic-validate the retrieval benchmark JSON."""
    payload = json.loads(benchmark_path.read_text(encoding="utf-8"))
    return RetrievalBenchmark.model_validate(payload)


def load_benchmark_split(split_path: Path) -> BenchmarkSplit:
    """Load and Pydantic-validate the deterministic benchmark split JSON."""
    payload = json.loads(split_path.read_text(encoding="utf-8"))
    return BenchmarkSplit.model_validate(payload)


def compute_metrics(records: Sequence[Dict[str, Any]], top_k: int = 3) -> Dict[str, Any]:
    """Compute exact retrieval metrics from per-query evaluation records."""
    supported = [r for r in records if r["expected_status"] == "sufficient"]
    unsupported_in_domain = [
        r for r in records if r["domain"] == "in_domain" and r["expected_status"] == "insufficient"
    ]
    ood = [r for r in records if r["domain"] != "in_domain"]

    precisions: List[float] = []
    recalls: List[float] = []
    mrrs: List[float] = []
    false_rejections = 0

    for r in supported:
        expected = set(r["expected_relevant_chunk_ids"])
        returned = list(r["returned_chunk_ids"][:top_k])
        if not returned:
            false_rejections += 1
        rel_hits = sum(1 for cid in returned if cid in expected)
        precisions.append(rel_hits / float(top_k))
        recalls.append(rel_hits / float(len(expected)) if expected else 0.0)
        rr = 0.0
        for rank, cid in enumerate(returned, start=1):
            if cid in expected:
                rr = 1.0 / float(rank)
                break
        mrrs.append(rr)

    ood_false_accepts = sum(1 for r in ood if r["actual_status"] == "sufficient")
    unsupported_correct = sum(
        1 for r in unsupported_in_domain if r["actual_status"] == "insufficient"
    )

    def _mean(vals: List[float]) -> Optional[float]:
        return round(sum(vals) / len(vals), 4) if vals else None

    return {
        "total_queries": len(records),
        "supported_in_domain_queries": len(supported),
        "unsupported_class_queries": len(unsupported_in_domain),
        "out_of_domain_queries": len(ood),
        "precision_at_3": _mean(precisions),
        "recall_at_3": _mean(recalls),
        "mrr": _mean(mrrs),
        "in_domain_false_rejection_rate": (
            round(false_rejections / len(supported), 4) if supported else None
        ),
        "ood_false_acceptance_rate": (
            round(ood_false_accepts / len(ood), 4) if ood else None
        ),
        "unsupported_insufficient_correctness": (
            round(unsupported_correct / len(unsupported_in_domain), 4)
            if unsupported_in_domain
            else None
        ),
    }


def _evaluate_query_baseline(
    store: ChromaVectorStore,
    query_embedding: List[float],
    class_index: Optional[int],
    top_k: int,
    min_similarity: float,
) -> Tuple[str, List[Dict[str, Any]]]:
    hits = store.query(query_embedding=query_embedding, top_k=top_k, class_index=class_index)
    kept: List[Dict[str, Any]] = []
    for hit in hits:
        sim = cosine_distance_to_similarity(hit.distance)
        if sim < min_similarity:
            continue
        kept.append(
            {
                "chunk_id": hit.chunk_id,
                "source_id": str(hit.metadata.get("source_id", "")),
                "section_or_page": str(hit.metadata.get("section_or_page", "")),
                "similarity_score": sim,
                "distance": round(hit.distance, 6),
            }
        )
    kept.sort(key=lambda x: x["similarity_score"], reverse=True)
    return ("sufficient" if kept else "insufficient"), kept[:top_k]


def _evaluate_query_curated_allowlist(
    store: ChromaVectorStore,
    curated_map: Dict[str, KnowledgeChunk],
    query_embedding: List[float],
    class_index: Optional[int],
    top_k: int,
    min_similarity: float,
    total_index_count: int,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Filter existing ChromaDB hits to the 18 curated IDs using curated class metadata.

    Fetches ALL `total_index_count` candidates (unfiltered in ChromaDB) before filtering
    so results are never truncated by non-curated chunks or stale document-level tags.
    """
    if total_index_count == 0 or not curated_map:
        return "insufficient", []

    all_hits = store.query(
        query_embedding=query_embedding,
        top_k=total_index_count,
        class_index=None,
    )
    kept: List[Dict[str, Any]] = []
    for hit in all_hits:
        curated = curated_map.get(hit.chunk_id)
        if curated is None:
            continue
        if class_index is not None and class_index not in curated.class_indices:
            continue
        sim = cosine_distance_to_similarity(hit.distance)
        if sim < min_similarity:
            continue
        kept.append(
            {
                "chunk_id": hit.chunk_id,
                "source_id": curated.source_id,
                "section_or_page": curated.section_or_page,
                "similarity_score": sim,
                "distance": round(hit.distance, 6),
            }
        )
    kept.sort(key=lambda x: x["similarity_score"], reverse=True)
    top = kept[:top_k]
    return ("sufficient" if top else "insufficient"), top


def run_benchmark(
    benchmark_path: Path,
    curated_path: Path,
    output_path: Path,
    persist_dir: Optional[Path] = None,
    collection_name: Optional[str] = None,
    top_k: int = 3,
    min_similarity: Optional[float] = None,
) -> Dict[str, Any]:
    """Execute read-only baseline vs curated allowlist evaluation and save JSON report."""
    benchmark = load_benchmark(benchmark_path)
    curated_chunks = load_chunks_jsonl(curated_path)
    curated_map = {c.chunk_id: c for c in curated_chunks}
    threshold = settings.RETRIEVAL_MIN_SIMILARITY if min_similarity is None else min_similarity

    embedder = EmbeddingService()
    store = ChromaVectorStore(persist_dir=persist_dir, collection_name=collection_name)
    try:
        count_before = store.count()
        if count_before == 0:
            raise RuntimeError("ChromaDB collection is empty; cannot run benchmark.")

        # Embed all queries once deterministically so both modes share identical query vectors.
        embeddings = [embedder.embed_query(q.query) for q in benchmark.queries]

        baseline_records: List[Dict[str, Any]] = []
        curated_records: List[Dict[str, Any]] = []

        for q, q_emb in zip(benchmark.queries, embeddings):
            b_status, b_hits = _evaluate_query_baseline(
                store=store,
                query_embedding=q_emb,
                class_index=q.expected_class_index,
                top_k=top_k,
                min_similarity=threshold,
            )
            c_status, c_hits = _evaluate_query_curated_allowlist(
                store=store,
                curated_map=curated_map,
                query_embedding=q_emb,
                class_index=q.expected_class_index,
                top_k=top_k,
                min_similarity=threshold,
                total_index_count=count_before,
            )
            base_meta = {
                "query_id": q.query_id,
                "language": q.language,
                "query": q.query,
                "domain": q.domain,
                "expected_class_index": q.expected_class_index,
                "expected_status": q.expected_status,
                "expected_relevant_chunk_ids": list(q.expected_relevant_chunk_ids),
            }
            baseline_records.append(
                {
                    **base_meta,
                    "actual_status": b_status,
                    "returned_chunk_ids": [h["chunk_id"] for h in b_hits],
                    "hits": b_hits,
                }
            )
            curated_records.append(
                {
                    **base_meta,
                    "actual_status": c_status,
                    "returned_chunk_ids": [h["chunk_id"] for h in c_hits],
                    "hits": c_hits,
                }
            )

        count_after = store.count()
        assert count_before == count_after, f"ChromaDB count changed: {count_before} -> {count_after}"

        def _summarize(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
            return {
                "overall": compute_metrics(recs, top_k=top_k),
                "by_language": {
                    lang: compute_metrics([r for r in recs if r["language"] == lang], top_k=top_k)
                    for lang in ("en", "hi", "te")
                },
            }

        report: Dict[str, Any] = {
            "benchmark_name": benchmark.benchmark_name,
            "config": {
                "embedding_model": embedder.model_name,
                "embedding_device": embedder.device,
                "collection_name": store.collection_name,
                "distance_metric": store.distance_metric,
                "top_k": top_k,
                "min_similarity": threshold,
                "curated_chunk_count": len(curated_map),
                "chromadb_count_before": count_before,
                "chromadb_count_after": count_after,
            },
            "metric_definitions": {
                "precision_at_3": "Over supported in-domain queries (expected_status='sufficient'): mean of (# relevant in top 3) / 3.",
                "recall_at_3": "Over supported in-domain queries: mean of (# relevant in top 3) / (# expected relevant chunk IDs).",
                "mrr": "Over supported in-domain queries: mean reciprocal rank (1/rank of first relevant chunk in top 3, else 0).",
                "in_domain_false_rejection_rate": "Fraction of supported in-domain queries returning 0 results / insufficient.",
                "ood_false_acceptance_rate": "Fraction of out_of_domain queries returning >=1 result / sufficient.",
                "unsupported_insufficient_correctness": "Fraction of unsupported-class (3, 6, 9) queries returning 0 results / insufficient.",
            },
            "baseline_128": {
                "metrics": _summarize(baseline_records),
                "queries": baseline_records,
            },
            "curated_18_allowlist": {
                "metrics": _summarize(curated_records),
                "queries": curated_records,
            },
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return report
    finally:
        store.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run KisanAI multilingual retrieval benchmark (read-only on ChromaDB)."
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=PROJECT_ROOT / "data" / "evaluation" / "retrieval_benchmark.json",
    )
    parser.add_argument(
        "--curated",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_curated.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data" / "evaluation" / "results" / "retrieval_eval_baseline_vs_curated.json",
    )
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    report = run_benchmark(
        benchmark_path=args.benchmark,
        curated_path=args.curated,
        output_path=args.output,
        top_k=args.top_k,
    )
    print(f"Benchmark saved to {args.output}")
    print(
        f"ChromaDB count before={report['config']['chromadb_count_before']} | "
        f"after={report['config']['chromadb_count_after']}"
    )
    for mode in ("baseline_128", "curated_18_allowlist"):
        print(f"\n=== {mode} ===")
        print("  overall:", json.dumps(report[mode]["metrics"]["overall"]))
        for lang in ("en", "hi", "te"):
            print(f"  {lang}     :", json.dumps(report[mode]["metrics"]["by_language"][lang]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
