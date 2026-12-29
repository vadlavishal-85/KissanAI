"""Unit and integrity tests for Phase 4 Step 2 P0 agricultural safety remediation."""

import hashlib
import json
import sys
import tempfile
from pathlib import Path

from unittest.mock import patch

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.core.config import settings  # noqa: E402
from app.models.efficientnet_classifier import CLASS_NAMES  # noqa: E402
from app.schemas.retrieval import RetrievalRequest  # noqa: E402
from app.services.embedding_service import EmbeddingService  # noqa: E402
from app.services.evidence_safety import (  # noqa: E402
    assess_text_safety,
    summarize_assessments,
)
from app.services.knowledge_base import load_chunks_jsonl  # noqa: E402
from app.services.retrieval_service import (  # noqa: E402
    SUPPORTED_EVIDENCE_CLASSES,
    UNSUPPORTED_EVIDENCE_CLASSES,
    RetrievalServiceError,
    retrieve_evidence,
)
from app.services.vector_store import ChromaVectorStore, VectorStoreError  # noqa: E402
from build_safe_evidence_v2 import (  # noqa: E402
    PROTECTED_COLLECTIONS,
    build_safe_collection,
    build_safe_dataset,
)

EXPECTED_APPROVED_IDS = {
    "chk_890825f22c5c3fea",
    "chk_ffdd1ba2907c067a",
    "chk_da0ce08d9c438885",
    "chk_c4f6150ff08a1801",
    "chk_092298e4b192222e",
    "chk_8206acd0ce32de91",
    "chk_41cc807cdc55f49f",
    "chk_b2716d0fb6ff16e8",
}

EXPECTED_QUARANTINED_IDS = {
    "chk_272250f8bf17aa62",
    "chk_ca7d75dbd7430c29",
    "chk_2fa4493a72544cd5",
    "chk_7ba89187ba92c971",
    "chk_19a020d57de4a70d",
    "chk_7aa540316e80cb14",
    "chk_2a5731386774edba",
    "chk_62597a158e250c06",
    "chk_03970f8709028f6e",
    "chk_6a062807a4e3cc24",
}

CURATED_PATH = PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_curated.jsonl"
SAFE_V2_PATH = PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_safe_v2.jsonl"
MANIFEST_V2_PATH = PROJECT_ROOT / "data" / "documents" / "processed" / "quarantine_manifest_v2.json"


@pytest.mark.parametrize(
    "sample",
    [
        "Spray captafol @0.2% on foliage.",
        "Apply phorate 10% CG @ 6,000 g/acre.",
        "Spray dimethoate 30% EC for vector control.",
        "Use carbofuran 3% CG @ 16,000 g/acre.",
        "Spray Agrimycin-100 @ 0.1g/lit thrice at 10 days intervals.",
        "Apply streptomycin sulphate solution.",
        "Dip seeds in streptocycline before sowing.",
        "Seed treatment with captan 75% WS @ 20-30 g/Kg seed.",
        "Spray copper oxy chloride 50% WP in 300 l of water.",
        "Apply metriam 75% WG or cyazafamid 34.5% SC.",
        "Spot drench with Carbendazim @ 1g/lit.",
        "Apply unknown chemical X at 250 ppm or 2.5 ml/lit twice at 15 days interval.",
    ],
)
def test_safety_validator_catches_prohibited_antibiotics_and_dosages(sample: str) -> None:
    result = assess_text_safety(sample)
    assert result.is_safe is False
    assert result.status == "quarantined_chemical"
    assert len(result.risk_indicators) >= 1


def test_safety_validator_catches_off_crop_and_mixed_content() -> None:
    off_crop = assess_text_safety("For purple blotch of onion, monitor humidity and remove debris.")
    assert off_crop.is_safe is False
    assert off_crop.status == "quarantined_off_crop"

    mixed = assess_text_safety(
        "Remove infected tomato leaves. For purple blotch of onion, spray Tebuconazole @ 1.5 ml/lit."
    )
    assert mixed.is_safe is False
    assert mixed.status == "quarantined_mixed_or_uncertain"

    empty = assess_text_safety("   ")
    assert empty.is_safe is False
    assert empty.status == "quarantined_mixed_or_uncertain"


def test_safety_validator_allows_clean_diagnostic_and_cultural_ipm() -> None:
    diag = assess_text_safety(
        "Red spider mites feed on over 100 plants including cucurbits, brinjal and okra. "
        "Affected leaves become bronzed with fine webbing. Predatory mites are natural enemies."
    )
    assert diag.is_safe is True
    assert diag.status == "approved_diagnostic"

    cultural = assess_text_safety(
        "Set up yellow sticky traps 15 cm above canopy @ 4-5 traps/acre to monitor whitefly. "
        "Collect 200-300 g soil sample and pass through 200-mesh sieve into a 250-ml beaker."
    )
    assert cultural.is_safe is True
    assert cultural.status == "approved_cultural_ipm"


def test_build_safe_dataset_refuses_protected_targets() -> None:
    with pytest.raises(ValueError, match="Refusing to overwrite"):
        build_safe_dataset(CURATED_PATH, CURATED_PATH, MANIFEST_V2_PATH)
    for protected in PROTECTED_COLLECTIONS:
        with pytest.raises(ValueError, match="protected collection"):
            build_safe_collection([], collection_name=protected)


def test_temp_dir_safe_dataset_and_manifest_consistency() -> None:
    if not CURATED_PATH.is_file():
        pytest.skip("Local curated chunk artifact not present in this clone.")

    with tempfile.TemporaryDirectory(prefix="kisanai_safety_test_") as tmpdir:
        out_safe = Path(tmpdir) / "safe.jsonl"
        out_man = Path(tmpdir) / "manifest.json"
        approved, manifest = build_safe_dataset(CURATED_PATH, out_safe, out_man)
        assert len(approved) == 8
        assert {c.chunk_id for c in approved} == EXPECTED_APPROVED_IDS
        assert manifest["counts"]["total"] == 18
        assert manifest["counts"]["approved_total"] == 8
        assert manifest["counts"]["quarantined_total"] == 10
        assert sum(manifest["counts"][k] for k in (
            "approved_diagnostic",
            "approved_cultural_ipm",
            "quarantined_chemical",
            "quarantined_off_crop",
            "quarantined_mixed_or_uncertain",
        )) == 18
        assert manifest["approved_class_coverage"]["2"] == 0
        assert manifest["approved_class_coverage"]["3"] == 0
        assert manifest["approved_class_coverage"]["6"] == 0
        assert manifest["approved_class_coverage"]["9"] == 0


def test_local_safe_v2_artifacts_and_chromadb_collections_integrity() -> None:
    if not (CURATED_PATH.is_file() and SAFE_V2_PATH.is_file() and MANIFEST_V2_PATH.is_file()):
        pytest.skip("Local processed safety artifacts not present in this clone.")

    # Verify original curated file SHA-256 unchanged.
    assert (
        hashlib.sha256(CURATED_PATH.read_bytes()).hexdigest()
        == "758d0dafc93fec347b73c06e22c3894386c3dd8f44e36b01de883ee4bd042189"
    )
    safe_chunks = load_chunks_jsonl(SAFE_V2_PATH)
    safe_ids = {c.chunk_id for c in safe_chunks}
    assert safe_ids == EXPECTED_APPROVED_IDS
    assert safe_ids.isdisjoint(EXPECTED_QUARANTINED_IDS)

    manifest = json.loads(MANIFEST_V2_PATH.read_text(encoding="utf-8"))
    man_ids = {e["chunk_id"] for e in manifest["entries"]}
    assert man_ids == EXPECTED_APPROVED_IDS | EXPECTED_QUARANTINED_IDS

    # Confirm all 3 ChromaDB collections remain distinct and intact.
    old_s = ChromaVectorStore(collection_name="kisanai_tomato_kb")
    v1_s = ChromaVectorStore(collection_name="kisanai_tomato_kb_curated_v1")
    v2_s = ChromaVectorStore(collection_name="kisanai_tomato_kb_safe_v2")
    try:
        assert old_s.count() == 128
        assert v1_s.count() == 18
        assert v2_s.count() == 8
        v2_col = v2_s._get_existing_collection()
        v2_ids = set(v2_col.get()["ids"])
        assert v2_ids == EXPECTED_APPROVED_IDS
        assert v2_ids.isdisjoint(EXPECTED_QUARANTINED_IDS)
    finally:
        v2_s.close()
        v1_s.close()
        old_s.close()

    # Production default switched to safe_v2; threshold & top_k unchanged.
    assert settings.CHROMA_COLLECTION_NAME == "kisanai_tomato_kb_safe_v2"
    assert settings.RETRIEVAL_MIN_SIMILARITY == 0.35
    assert settings.RETRIEVAL_TOP_K == 5
    assert SUPPORTED_EVIDENCE_CLASSES == frozenset({0, 1, 4, 5, 7, 8})
    assert UNSUPPORTED_EVIDENCE_CLASSES == frozenset({2, 3, 6, 9})
    assert len(CLASS_NAMES) == 10


def test_no_fallback_to_old_collections_when_safe_collection_unavailable() -> None:
    """Missing/broken safe_v2 collection must fail safely without reading older collections."""
    with tempfile.TemporaryDirectory(prefix="kisanai_nofallback_", ignore_cleanup_errors=True) as tmpdir:
        missing_store = ChromaVectorStore(
            persist_dir=Path(tmpdir) / "empty_db",
            collection_name="kisanai_tomato_kb_safe_v2",
        )
        embedder = EmbeddingService(encoder=lambda texts: [[1.0] + [0.0] * 383 for _ in texts], device="cpu")
        try:
            empty_res = retrieve_evidence(
                RetrievalRequest(query="early blight symptoms", class_index=1, top_k=5),
                embedding_service=embedder,
                vector_store=missing_store,
            )
            assert empty_res.evidence_status == "empty_index"
            assert empty_res.collection_name == "kisanai_tomato_kb_safe_v2"
            assert empty_res.result_count == 0

            with patch.object(ChromaVectorStore, "count", side_effect=VectorStoreError("safe db down")):
                with pytest.raises(RetrievalServiceError) as exc_info:
                    retrieve_evidence(
                        RetrievalRequest(query="early blight symptoms", class_index=1, top_k=5),
                        embedding_service=embedder,
                        vector_store=missing_store,
                    )
                assert exc_info.value.status_code == 503
        finally:
            missing_store.close()


def test_summarize_assessments_counts() -> None:
    results = {
        "a": assess_text_safety("Early blight causes concentric rings on older tomato leaves."),
        "b": assess_text_safety("Set up yellow sticky traps @ 4-5 traps/acre."),
        "c": assess_text_safety("Spray mancozeb 75% WP @ 600 g in 300 l of water."),
    }
    summary = summarize_assessments(results)
    assert summary["total"] == 3
    assert summary["approved_total"] == 2
    assert summary["quarantined_total"] == 1
