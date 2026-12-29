"""Build the safety-remediated v2 tomato evidence dataset, manifest, and ChromaDB index.

Strictly preserves:
- `data/documents/processed/chunks.jsonl`
- `data/documents/processed/chunks_tomato_curated.jsonl`
- `kisanai_tomato_kb` (128 records)
- `kisanai_tomato_kb_curated_v1` (18 records)

Creates (git-ignored):
- `data/documents/processed/chunks_tomato_safe_v2.jsonl`
- `data/documents/processed/quarantine_manifest_v2.json`
- Separate ChromaDB collection `kisanai_tomato_kb_safe_v2` (does NOT change prod default)
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.schemas.knowledge import KnowledgeChunk  # noqa: E402
from app.services.embedding_service import EmbeddingService  # noqa: E402
from app.services.evidence_safety import (  # noqa: E402
    SafetyAssessment,
    assess_text_safety,
    summarize_assessments,
)
from app.services.knowledge_base import load_chunks_jsonl, write_chunks_jsonl  # noqa: E402
from app.services.vector_store import ChromaVectorStore  # noqa: E402

SAFE_COLLECTION_NAME = "kisanai_tomato_kb_safe_v2"
PROTECTED_COLLECTIONS = frozenset({"kisanai_tomato_kb", "kisanai_tomato_kb_curated_v1"})


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_safe_dataset(
    input_path: Path,
    safe_output_path: Path,
    manifest_output_path: Path,
) -> Tuple[List[KnowledgeChunk], Dict[str, object]]:
    """Classify all curated chunks, write safe JSONL and quarantine manifest."""
    if safe_output_path.resolve() == input_path.resolve():
        raise ValueError("Refusing to overwrite input curated chunks file.")
    if manifest_output_path.resolve() == input_path.resolve():
        raise ValueError("Refusing to overwrite input curated chunks file.")

    input_sha_before = _file_sha256(input_path)
    chunks = load_chunks_jsonl(input_path)

    approved_chunks: List[KnowledgeChunk] = []
    assessments: Dict[str, SafetyAssessment] = {}
    manifest_entries: List[Dict[str, object]] = []

    for chunk in chunks:
        assessment = assess_text_safety(chunk.text)
        assessments[chunk.chunk_id] = assessment
        if assessment.is_safe:
            approved_chunks.append(chunk)
        manifest_entries.append(
            {
                "chunk_id": chunk.chunk_id,
                "source_id": chunk.source_id,
                "section_or_page": chunk.section_or_page,
                "class_indices": list(chunk.class_indices),
                "safety_status": assessment.status,
                "is_safe": assessment.is_safe,
                "reasons": list(assessment.reasons),
                "detected_risk_indicators": list(assessment.risk_indicators),
                "review_status": "auto_screened_pending_human_signoff" if not assessment.is_safe else "auto_screened_clean",
                "future_safe_summary_possible": assessment.future_safe_summary_possible,
            }
        )

    counts = summarize_assessments(assessments)
    class_coverage: Dict[str, int] = {str(i): 0 for i in range(10)}
    for chunk in approved_chunks:
        for idx in chunk.class_indices:
            class_coverage[str(idx)] += 1

    safe_output_path.parent.mkdir(parents=True, exist_ok=True)
    write_chunks_jsonl(approved_chunks, safe_output_path)

    input_sha_after = _file_sha256(input_path)
    assert input_sha_before == input_sha_after, "Input curated chunk file changed unexpectedly!"

    manifest = {
        "schema_version": "1.0.0",
        "source_file": str(input_path.name),
        "source_sha256": input_sha_before,
        "safe_output_file": str(safe_output_path.name),
        "safe_output_sha256": _file_sha256(safe_output_path),
        "scope_notice": (
            "Deterministic content-safety filter ONLY; does not verify current Indian "
            "CIB&RC legal registration or product labels."
        ),
        "counts": counts,
        "approved_class_coverage": class_coverage,
        "entries": manifest_entries,
    }
    manifest_output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_output_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return approved_chunks, manifest


def build_safe_collection(
    approved_chunks: List[KnowledgeChunk],
    collection_name: str = SAFE_COLLECTION_NAME,
    persist_dir: Path | None = None,
) -> Dict[str, object]:
    """Index approved safe chunks into a distinct ChromaDB collection (offline only)."""
    if collection_name in PROTECTED_COLLECTIONS:
        raise ValueError(f"Refusing to modify protected collection '{collection_name}'.")

    store = ChromaVectorStore(
        persist_dir=persist_dir,
        collection_name=collection_name,
        distance_metric=settings.CHROMA_DISTANCE_METRIC,
    )
    try:
        existing = store.count()
        if existing > 0:
            raise RuntimeError(
                f"Collection '{collection_name}' already contains {existing} record(s); "
                "refusing to overwrite automatically."
            )

        if not approved_chunks:
            return {"collection_name": collection_name, "indexed": 0, "count": 0}

        embedder = EmbeddingService()
        embedder._ensure_local_model_present()
        embeddings = embedder.embed_documents([c.text for c in approved_chunks], batch_size=len(approved_chunks))
        inserted = store.upsert_chunks(approved_chunks, embeddings, batch_size=len(approved_chunks))
        final_count = store.count()
        return {
            "collection_name": collection_name,
            "device": embedder.device,
            "indexed": inserted,
            "count": final_count,
        }
    finally:
        store.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run P0 safety remediation and build kisanai_tomato_kb_safe_v2."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_curated.jsonl",
    )
    parser.add_argument(
        "--safe-output",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_safe_v2.jsonl",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "quarantine_manifest_v2.json",
    )
    parser.add_argument(
        "--collection",
        type=str,
        default=SAFE_COLLECTION_NAME,
    )
    parser.add_argument(
        "--skip-index",
        action="store_true",
        help="Generate safe JSONL and manifest without building the ChromaDB collection.",
    )
    args = parser.parse_args()

    approved, manifest = build_safe_dataset(
        input_path=args.input,
        safe_output_path=args.safe_output,
        manifest_output_path=args.manifest,
    )
    print("Safety counts:", json.dumps(manifest["counts"]))
    print("Approved class coverage:", json.dumps(manifest["approved_class_coverage"]))
    print(f"Safe dataset written to: {args.safe_output}")
    print(f"Quarantine manifest written to: {args.manifest}")

    if not args.skip_index:
        idx_info = build_safe_collection(approved, collection_name=args.collection)
        print("Safe collection build:", json.dumps(idx_info))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
