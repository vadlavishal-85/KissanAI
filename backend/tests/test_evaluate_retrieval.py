"""Tests for multilingual retrieval benchmark schema, OOD expansion, split integrity, and metrics."""

import hashlib
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.schemas.knowledge import KnowledgeChunk  # noqa: E402
from app.services.knowledge_base import load_chunks_jsonl  # noqa: E402
from app.services.vector_store import ChromaVectorStore  # noqa: E402
from curate_tomato_chunks import APPROVED_CHUNK_TAGS  # noqa: E402
from evaluate_retrieval import (  # noqa: E402
    OOD_DOMAINS,
    BenchmarkQuery,
    BenchmarkSplit,
    _evaluate_query_curated_allowlist,
    compute_metrics,
    load_benchmark,
    load_benchmark_split,
)

BENCHMARK_PATH = PROJECT_ROOT / "data" / "evaluation" / "retrieval_benchmark.json"
SPLIT_PATH = PROJECT_ROOT / "data" / "evaluation" / "retrieval_benchmark_splits.json"
CURATED_PATH = PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_curated.jsonl"


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def test_benchmark_schema_coverage_and_uniqueness() -> None:
    """Benchmark must be valid, unique, preserve 90 in-domain queries, and include >=30 OOD."""
    bench = load_benchmark(BENCHMARK_PATH)
    assert len(bench.queries) >= 120
    assert len({q.query_id for q in bench.queries}) == len(bench.queries)

    in_domain = [q for q in bench.queries if not q.is_ood]
    ood = [q for q in bench.queries if q.is_ood]
    assert len(in_domain) == 90
    assert len(ood) >= 30

    # Verify all languages are valid and OOD has >=10 per language.
    assert {q.language for q in bench.queries} == {"en", "hi", "te"}
    ood_lang_counts = Counter(q.language for q in ood)
    for lang in ("en", "hi", "te"):
        assert ood_lang_counts[lang] >= 10, f"Expected >=10 OOD queries for {lang}"

    # Verify all 7 required non-agricultural domains are represented.
    assert {q.domain for q in ood} == set(OOD_DOMAINS)
    assert sum(1 for q in ood if q.is_hard_negative) >= 12

    for q in ood:
        assert q.domain in OOD_DOMAINS
        assert q.expected_class_index is None
        assert q.expected_status == "insufficient"
        assert q.expected_relevant_chunk_ids == []
        assert q.expected_source_pages == []

    # Exactly 3 queries per class per language (en, hi, te) preserved for classes 0-9.
    counts = Counter((q.expected_class_index, q.language) for q in in_domain)
    for cls_idx in range(10):
        for lang in ("en", "hi", "te"):
            assert counts[(cls_idx, lang)] == 3, f"Missing coverage for class {cls_idx}, {lang}"

    # Unsupported local classes (3, 6, 9) remain insufficient with empty relevance labels.
    # All supported relevance IDs must belong to the approved 18-chunk curated allowlist.
    approved_ids = set(APPROVED_CHUNK_TAGS.keys())
    for q in in_domain:
        assert q.domain == "in_domain"
        assert q.is_hard_negative is False
        if q.expected_class_index in (3, 6, 9):
            assert q.expected_status == "insufficient"
            assert q.expected_relevant_chunk_ids == []
            assert q.expected_source_pages == []
        else:
            assert q.expected_status == "sufficient"
            assert len(q.expected_relevant_chunk_ids) >= 1
            for cid in q.expected_relevant_chunk_ids:
                assert cid in approved_ids, f"{q.query_id} references non-allowlisted chunk {cid}"


def test_calibration_and_held_out_split_integrity() -> None:
    """Split must be deterministic, disjoint, balanced, and leak-free across topic groups."""
    bench = load_benchmark(BENCHMARK_PATH)
    split = load_benchmark_split(SPLIT_PATH)
    assert split.benchmark_name == bench.benchmark_name
    assert split.split_seed == 20261225

    q_map = {q.query_id: q for q in bench.queries}
    cal_ids = set(split.calibration_query_ids)
    ho_ids = set(split.held_out_query_ids)
    assert cal_ids.isdisjoint(ho_ids)
    assert cal_ids | ho_ids == set(q_map.keys())

    # No duplicate normalized query texts across splits.
    cal_texts = {_normalize_text(q_map[i].query) for i in cal_ids}
    ho_texts = {_normalize_text(q_map[i].query) for i in ho_ids}
    assert cal_texts.isdisjoint(ho_texts), "Duplicate query text leaked across splits!"

    # No parallel EN/HI/TE topic-group leakage across splits.
    def _topic_group(qid: str) -> str:
        parts = qid.split("_")
        return f"{parts[0]}_{parts[2]}"

    cal_tgs = {_topic_group(i) for i in cal_ids}
    ho_tgs = {_topic_group(i) for i in ho_ids}
    assert cal_tgs.isdisjoint(ho_tgs)
    assert cal_tgs == set(split.calibration_topic_groups)
    assert ho_tgs == set(split.held_out_topic_groups)

    # Both splits must have balanced languages, all classes 0-9, and std + hard-neg OOD.
    for split_name, ids in (("calibration", cal_ids), ("held_out", ho_ids)):
        subset = [q_map[i] for i in ids]
        lang_counts = Counter(q.language for q in subset)
        assert lang_counts["en"] == lang_counts["hi"] == lang_counts["te"], (
            f"Unbalanced languages in {split_name}: {lang_counts}"
        )
        cls_present = {q.expected_class_index for q in subset if q.expected_class_index is not None}
        assert cls_present == set(range(10)), f"Missing classes in {split_name}"
        assert any(q.is_ood and not q.is_hard_negative for q in subset)
        assert any(q.is_ood and q.is_hard_negative for q in subset)

    # Rejects overlapping splits in BenchmarkSplit validator.
    with pytest.raises(ValidationError):
        BenchmarkSplit(
            benchmark_name=bench.benchmark_name,
            split_seed=1,
            methodology="bad",
            rationale="bad",
            limitations="bad",
            calibration_topic_groups=["cls0_01"],
            held_out_topic_groups=["cls0_01"],
            calibration_query_ids=["cls0_en_01"],
            held_out_query_ids=["cls0_en_01"],
        )


def test_benchmark_provenance_matches_curated_chunks_if_present() -> None:
    """Every expected chunk ID and source:page must exist in the curated 18-chunk corpus."""
    if not CURATED_PATH.is_file():
        pytest.skip("Local curated chunk artifact not present in this clone.")

    bench = load_benchmark(BENCHMARK_PATH)
    curated_map = {c.chunk_id: c for c in load_chunks_jsonl(CURATED_PATH)}

    for q in bench.queries:
        for cid in q.expected_relevant_chunk_ids:
            assert cid in curated_map, f"{q.query_id} references unknown chunk {cid}"
            chunk = curated_map[cid]
            assert q.expected_class_index in chunk.class_indices, (
                f"{q.query_id} expects class {q.expected_class_index}, not in {chunk.class_indices}"
            )
            expected_sp = f"{chunk.source_id}:{chunk.section_or_page}"
            assert expected_sp in q.expected_source_pages, (
                f"{q.query_id} missing expected source page '{expected_sp}'"
            )


def test_benchmark_query_validation_rejects_bad_entries() -> None:
    """Schema rejects invalid domain, OOD with class index, and insufficient with chunk IDs."""
    with pytest.raises(ValidationError):
        BenchmarkQuery(
            query_id="bad_ood_1",
            language="en",
            query="Kubernetes ingress setup",
            expected_class_index=1,
            expected_status="insufficient",
            expected_relevant_chunk_ids=[],
            expected_source_pages=[],
            domain="cloud_kubernetes",
        )

    with pytest.raises(ValidationError):
        BenchmarkQuery(
            query_id="bad_dom_1",
            language="en",
            query="Kubernetes ingress setup",
            expected_class_index=None,
            expected_status="insufficient",
            expected_relevant_chunk_ids=[],
            expected_source_pages=[],
            domain="out_of_domain",
        )

    with pytest.raises(ValidationError):
        BenchmarkQuery(
            query_id="bad_hn_1",
            language="en",
            query="Early blight symptoms",
            expected_class_index=1,
            expected_status="sufficient",
            expected_relevant_chunk_ids=["chk_092298e4b192222e"],
            expected_source_pages=["niphm_aesa_ipm_tomato_2014:page 50"],
            domain="in_domain",
            is_hard_negative=True,
        )

    with pytest.raises(ValidationError):
        BenchmarkQuery(
            query_id="bad_insuff_1",
            language="en",
            query="Leaf mold symptoms",
            expected_class_index=3,
            expected_status="insufficient",
            expected_relevant_chunk_ids=["chk_092298e4b192222e"],
            expected_source_pages=[],
            domain="in_domain",
        )


def test_compute_metrics_exact_calculations_and_determinism() -> None:
    """Verify exact P@3, R@3, MRR, OOD FA rate, FR rate, and insufficient correctness."""
    records = [
        # Hit at rank 1 (1/2 relevant -> P@3=1/3, R@3=1/2, MRR=1.0)
        {
            "domain": "in_domain",
            "expected_status": "sufficient",
            "expected_relevant_chunk_ids": ["a", "b"],
            "actual_status": "sufficient",
            "returned_chunk_ids": ["a", "x", "y"],
        },
        # Hit at rank 2 (1/1 relevant -> P@3=1/3, R@3=1.0, MRR=0.5)
        {
            "domain": "in_domain",
            "expected_status": "sufficient",
            "expected_relevant_chunk_ids": ["c"],
            "actual_status": "sufficient",
            "returned_chunk_ids": ["z", "c", "w"],
        },
        # False rejection (0 returned -> P@3=0, R@3=0, MRR=0, FR+=1)
        {
            "domain": "in_domain",
            "expected_status": "sufficient",
            "expected_relevant_chunk_ids": ["d"],
            "actual_status": "insufficient",
            "returned_chunk_ids": [],
        },
        # Unsupported class correctly rejected
        {
            "domain": "in_domain",
            "expected_status": "insufficient",
            "expected_relevant_chunk_ids": [],
            "actual_status": "insufficient",
            "returned_chunk_ids": [],
        },
        # Unsupported class wrongly accepted
        {
            "domain": "in_domain",
            "expected_status": "insufficient",
            "expected_relevant_chunk_ids": [],
            "actual_status": "sufficient",
            "returned_chunk_ids": ["x"],
        },
        # OOD wrongly accepted
        {
            "domain": "cloud_kubernetes",
            "expected_status": "insufficient",
            "expected_relevant_chunk_ids": [],
            "actual_status": "sufficient",
            "returned_chunk_ids": ["x"],
        },
        # OOD correctly rejected
        {
            "domain": "science_physics",
            "expected_status": "insufficient",
            "expected_relevant_chunk_ids": [],
            "actual_status": "insufficient",
            "returned_chunk_ids": [],
        },
    ]

    m1 = compute_metrics(records, top_k=3)
    m2 = compute_metrics(records, top_k=3)
    assert m1 == m2
    assert m1["total_queries"] == 7
    assert m1["precision_at_3"] == round((1 / 3 + 1 / 3 + 0.0) / 3, 4)
    assert m1["recall_at_3"] == round((0.5 + 1.0 + 0.0) / 3, 4)
    assert m1["mrr"] == round((1.0 + 0.5 + 0.0) / 3, 4)
    assert m1["in_domain_false_rejection_rate"] == round(1 / 3, 4)
    assert m1["ood_false_acceptance_rate"] == 0.5
    assert m1["unsupported_insufficient_correctness"] == 0.5


def test_benchmark_temp_dir_roundtrip_without_symlinks() -> None:
    """Confirm load_benchmark works cleanly using ordinary temporary directories."""
    with tempfile.TemporaryDirectory(prefix="kisanai_bench_test_") as tmpdir:
        copy_path = Path(tmpdir) / "bench.json"
        copy_path.write_bytes(BENCHMARK_PATH.read_bytes())
        loaded = load_benchmark(copy_path)
        assert loaded.benchmark_name == "kisanai_multilingual_retrieval_benchmark_v1"


def test_curated_allowlist_no_truncation_and_readonly_chromadb() -> None:
    """Allowlist evaluation fetches all candidates so non-curated top hits never hide curated ones."""
    def _make_chunk(cid: str, class_indices: list[int]) -> KnowledgeChunk:
        text = f"Sample tomato evidence text for {cid}."
        return KnowledgeChunk(
            chunk_id=cid,
            text=text,
            source_id="src_test",
            source_title="Test Source",
            publisher="Test Publisher",
            source_url="https://example.org/doc",
            publication_date=None,
            retrieval_date="2026-12-25",
            section_or_page="p.1",
            chunk_index=0,
            char_count=len(text),
            word_count=len(text.split()),
            content_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            class_indices=class_indices,
            class_names=["Tomato___Early_blight" if i == 1 else "Tomato___Late_blight" for i in class_indices],
            license="unknown",
            storage_permission="local_only_no_git",
        )

    chunks = [
        _make_chunk("chk_noncur_1", [1]),
        _make_chunk("chk_noncur_2", [1]),
        _make_chunk("chk_noncur_3", [1]),
        _make_chunk("chk_curated_a", [1]),
        _make_chunk("chk_curated_b", [2]),
    ]
    # Orthogonal-ish unit vectors so non-curated top-3 strictly beat curated chunks.
    embeddings = [
        [1.0, 0.0, 0.0, 0.0],
        [0.99, 0.141, 0.0, 0.0],
        [0.98, 0.199, 0.0, 0.0],
        [0.80, 0.60, 0.0, 0.0],
        [0.90, 0.436, 0.0, 0.0],
    ]
    with tempfile.TemporaryDirectory(
        prefix="kisanai_chroma_eval_", ignore_cleanup_errors=True
    ) as tmpdir:
        store = ChromaVectorStore(
            persist_dir=Path(tmpdir) / "db",
            collection_name="eval_test_col",
            distance_metric="cosine",
        )
        try:
            store.upsert_chunks(chunks, embeddings)
            assert store.count() == 5

            curated_map = {
                "chk_curated_a": chunks[3],
                "chk_curated_b": chunks[4],
            }
            # Query for class 1: all 3 non-curated beat chk_curated_a, and chk_curated_b is class 2.
            status, hits = _evaluate_query_curated_allowlist(
                store=store,
                curated_map=curated_map,
                query_embedding=[1.0, 0.0, 0.0, 0.0],
                class_index=1,
                top_k=3,
                min_similarity=0.35,
                total_index_count=5,
            )
            assert status == "sufficient"
            assert [h["chunk_id"] for h in hits] == ["chk_curated_a"]
            # Must remain strictly read-only.
            assert store.count() == 5
        finally:
            store.close()
