"""Tests for reproducible evidence-based tomato chunk curation (ESET-safe)."""

import hashlib
import json
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import List

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.models.efficientnet_classifier import CLASS_NAMES  # noqa: E402
from app.schemas.knowledge import KnowledgeChunk  # noqa: E402
from app.services.knowledge_base import (  # noqa: E402
    KnowledgeValidationError,
    compute_text_sha256,
    load_chunks_jsonl,
    write_chunks_jsonl,
)
from curate_tomato_chunks import (  # noqa: E402
    APPROVED_CHUNK_TAGS,
    EXCLUDED_CANDIDATE_IDS,
    TOTAL_AUDIT_CANDIDATES,
    UNSUPPORTED_LOCAL_CLASSES,
    curate_chunks,
)


@pytest.fixture
def curate_dir() -> Iterator[Path]:
    """Provide an ordinary temporary directory with zero symlinks."""
    with tempfile.TemporaryDirectory(prefix="kisanai_curate_test_") as temp_dir:
        yield Path(temp_dir)


def _make_raw_chunk(
    chunk_id: str,
    source_id: str = "niphm_aesa_ipm_tomato_2014",
    section_or_page: str = "page 50",
    chunk_index: int = 0,
    text: str = "Early blight tomato leaf spot evidence text.",
    class_indices: List[int] | None = None,
) -> KnowledgeChunk:
    cidx = class_indices if class_indices is not None else [0, 1, 2, 4, 5, 7, 8, 9]
    return KnowledgeChunk(
        chunk_id=chunk_id,
        source_id=source_id,
        source_title="Test Source Title",
        publisher="Test Publisher",
        source_url="https://example.org/doc",
        publication_date="2014-01",
        retrieval_date="2026-12-25",
        license="Local test only",
        storage_permission="local_only_no_git",
        class_indices=cidx,
        class_names=[CLASS_NAMES[i] for i in cidx],
        section_or_page=section_or_page,
        chunk_index=chunk_index,
        text=text,
        char_count=len(text),
        word_count=len(text.split()),
        content_sha256=compute_text_sha256(text),
    )


def test_approved_constants_reconcile_22_minus_4_equals_18() -> None:
    """Audit candidate math must stay reconciled and exclude classes 3, 6 & 9."""
    assert TOTAL_AUDIT_CANDIDATES == 22
    assert len(APPROVED_CHUNK_TAGS) == 18
    for excluded_id in (
        "chk_9f94dbbb3b33722f",
        "chk_0f499829ccf85507",
        "chk_5d2fcc630b55e7c6",
        "chk_4e0a0eb1c1c6201e",
    ):
        assert excluded_id in EXCLUDED_CANDIDATE_IDS
        assert excluded_id not in APPROVED_CHUNK_TAGS
    for tags in APPROVED_CHUNK_TAGS.values():
        assert 3 not in tags
        assert 6 not in tags
        assert 9 not in tags


def test_curate_selects_approved_preserves_provenance_and_is_deterministic(curate_dir: Path) -> None:
    """Curation preserves text/IDs/hashes/provenance, updates tags, and is deterministic."""
    c_keep_1 = _make_raw_chunk("chk_keep_1", source_id="src_b", section_or_page="page 23", chunk_index=2, text="Early and late blight.")
    c_keep_2 = _make_raw_chunk("chk_keep_2", source_id="src_a", section_or_page="page 50", chunk_index=1, text="Early blight concentric rings.")
    c_excl = _make_raw_chunk("chk_9f94dbbb3b33722f", source_id="src_a", section_or_page="page 27", chunk_index=0, text="Legacy chemical lines.")
    c_other = _make_raw_chunk("chk_non_tomato", source_id="src_b", section_or_page="page 5", chunk_index=0, text="Mango powdery mildew.")

    in_path = curate_dir / "chunks.jsonl"
    out_1 = curate_dir / "curated_1.jsonl"
    out_2 = curate_dir / "curated_2.jsonl"
    write_chunks_jsonl([c_keep_1, c_excl, c_other, c_keep_2], in_path)
    orig_sha = hashlib.sha256(in_path.read_bytes()).hexdigest()

    tag_map = {"chk_keep_1": [2, 1], "chk_keep_2": [1]}
    curated_1, summary = curate_chunks(in_path, out_1, tag_map=tag_map)
    curated_2, _ = curate_chunks(in_path, out_2, tag_map=tag_map)

    assert len(curated_1) == 2
    assert summary["original_count"] == 4
    assert summary["retained_count"] == 2
    assert summary["excluded_count"] == 2
    assert summary["original_unchanged"] is True
    assert hashlib.sha256(in_path.read_bytes()).hexdigest() == orig_sha
    assert out_1.read_bytes() == out_2.read_bytes()

    # Deterministic order: src_a before src_b
    assert [c.chunk_id for c in curated_1] == ["chk_keep_2", "chk_keep_1"]
    assert curated_1[0].text == c_keep_2.text
    assert curated_1[0].content_sha256 == c_keep_2.content_sha256
    assert curated_1[0].source_id == c_keep_2.source_id
    assert curated_1[0].section_or_page == c_keep_2.section_or_page
    assert curated_1[0].class_indices == [1]
    assert curated_1[0].class_names == [CLASS_NAMES[1]]
    assert curated_1[1].class_indices == [1, 2]
    assert curated_1[1].class_names == [CLASS_NAMES[1], CLASS_NAMES[2]]
    assert summary["per_class_coverage"][3] == 0
    assert summary["per_class_coverage"][6] == 0


def test_curate_refuses_to_overwrite_input(curate_dir: Path) -> None:
    """Output path equal to input path must be rejected."""
    in_path = curate_dir / "chunks.jsonl"
    write_chunks_jsonl([_make_raw_chunk("chk_keep_1")], in_path)
    with pytest.raises(KnowledgeValidationError, match="differ from input"):
        curate_chunks(in_path, in_path, tag_map={"chk_keep_1": [1]})


def test_curate_rejects_duplicate_ids_in_input(curate_dir: Path) -> None:
    """Duplicate chunk_id rows in input JSONL must raise KnowledgeValidationError."""
    in_path = curate_dir / "dup.jsonl"
    out_path = curate_dir / "out.jsonl"
    c1 = _make_raw_chunk("chk_duplicate_1")
    write_chunks_jsonl([c1, c1], in_path)
    with pytest.raises(KnowledgeValidationError, match="Duplicate chunk_id"):
        curate_chunks(in_path, out_path, tag_map={"chk_duplicate_1": [1]})


def test_curate_rejects_invalid_and_unsupported_class_tags(curate_dir: Path) -> None:
    """Out-of-range, empty, excluded-candidate, and unsupported classes 3/6 must fail."""
    in_path = curate_dir / "in.jsonl"
    out_path = curate_dir / "out.jsonl"
    write_chunks_jsonl(
        [_make_raw_chunk("chk_valid_001"), _make_raw_chunk("chk_9f94dbbb3b33722f")], in_path
    )

    with pytest.raises(KnowledgeValidationError, match="Invalid class index"):
        curate_chunks(in_path, out_path, tag_map={"chk_valid_001": [10]})

    with pytest.raises(KnowledgeValidationError, match="Empty class tag"):
        curate_chunks(in_path, out_path, tag_map={"chk_valid_001": []})

    with pytest.raises(KnowledgeValidationError, match="Excluded chunk ID"):
        curate_chunks(in_path, out_path, tag_map={"chk_9f94dbbb3b33722f": [0, 1]})

    for bad_cls in UNSUPPORTED_LOCAL_CLASSES:
        with pytest.raises(KnowledgeValidationError, match="Unsupported local class"):
            curate_chunks(in_path, out_path, tag_map={"chk_valid_001": [bad_cls]})


def test_curate_rejects_missing_provenance(curate_dir: Path) -> None:
    """Input JSONL with blank source_id or section_or_page must fail validation."""
    in_path = curate_dir / "bad_prov.jsonl"
    out_path = curate_dir / "out.jsonl"
    chunk_dict = _make_raw_chunk("chk_bad_prov_1").model_dump()
    chunk_dict["section_or_page"] = ""
    in_path.write_text(json.dumps(chunk_dict) + "\n", encoding="utf-8")

    with pytest.raises(KnowledgeValidationError):
        curate_chunks(in_path, out_path, tag_map={"chk_bad_prov_1": [1]})


def test_curated_local_artifact_matches_original_if_present() -> None:
    """If local chunks.jsonl and curated output exist, verify full integrity & exclusions."""
    orig_path = PROJECT_ROOT / "data" / "documents" / "processed" / "chunks.jsonl"
    curated_path = PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_curated.jsonl"
    if not orig_path.is_file() or not curated_path.is_file():
        pytest.skip("Local processed chunk artifacts not present in this clone.")

    orig_map = {c.chunk_id: c for c in load_chunks_jsonl(orig_path)}
    curated = load_chunks_jsonl(curated_path)

    assert len(curated) == 18
    curated_ids = {c.chunk_id for c in curated}
    for excluded_id in EXCLUDED_CANDIDATE_IDS:
        assert excluded_id not in curated_ids
    for c in curated:
        orig = orig_map[c.chunk_id]
        assert c.text == orig.text
        assert c.content_sha256 == orig.content_sha256
        assert c.source_id == orig.source_id
        assert c.section_or_page == orig.section_or_page
        assert c.class_indices == sorted(APPROVED_CHUNK_TAGS[c.chunk_id])
        assert 3 not in c.class_indices
        assert 6 not in c.class_indices
        assert 9 not in c.class_indices
