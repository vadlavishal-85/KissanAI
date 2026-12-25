"""Reproducible evidence-based curation of KisanAI's tomato knowledge chunks.

Reads the original `data/documents/processed/chunks.jsonl` without modifying it
and writes a curated tomato-specific dataset with chunk-level `class_indices` to
`data/documents/processed/chunks_tomato_curated.jsonl`.
"""

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Dict, List, Mapping, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES  # noqa: E402
from app.schemas.knowledge import KnowledgeChunk  # noqa: E402
from app.services.knowledge_base import (  # noqa: E402
    KnowledgeValidationError,
    load_chunks_jsonl,
    write_chunks_jsonl,
)

# Classes without local verified PDF/text chunk evidence — never fabricate tags.
# Class 3 (Leaf Mold) & 6 (Target Spot): absent from local PDFs.
# Class 9 (Healthy): Step 2A audit confirmed none of the 8 previously tagged chunks
# describe identifiable healthy tomato leaves/plant state characteristics.
UNSUPPORTED_LOCAL_CLASSES: Set[int] = {3, 6, 9}

# Explicitly excluded audit candidates:
# - chk_9f94dbbb3b33722f: primarily legacy chemical spray lines (NIPHM p. 27)
# - chk_0f499829ccf85507: general botanical crop description only (NIPHM p. 13)
# - chk_5d2fcc630b55e7c6: general field scouting instructions only (NIPHM p. 21)
# - chk_4e0a0eb1c1c6201e: general IPM Do's & Don'ts only (NIPHM p. 56)
EXCLUDED_CANDIDATE_IDS: Set[str] = {
    "chk_9f94dbbb3b33722f",
    "chk_0f499829ccf85507",
    "chk_5d2fcc630b55e7c6",
    "chk_4e0a0eb1c1c6201e",
}

# Exact 18 approved chunks retained after Step 2 + Step 2A (22 audit candidates minus 4 excluded).
APPROVED_CHUNK_TAGS: Dict[str, List[int]] = {
    # NIPHM Tomato-R.pdf (14 retained chunks)
    "chk_890825f22c5c3fea": [7],     # p. 22: Sticky traps (whitefly/ToLCV vector monitoring)
    "chk_272250f8bf17aa62": [7],     # p. 26: ToLCV resistant varieties
    "chk_ca7d75dbd7430c29": [1],     # p. 27: Early blight cultural/stage entry
    "chk_2fa4493a72544cd5": [7],     # p. 28: Leaf curl nursery/vector management
    "chk_7ba89187ba92c971": [1, 2],  # p. 29: EB/LB stage entry
    "chk_19a020d57de4a70d": [4, 5, 7],  # p. 29: Leaf curl, Septoria, Red spider mites stage entry
    "chk_7aa540316e80cb14": [0, 7, 8],  # p. 31: Reproductive pointers (BLS, Leaf curl, Mosaic)
    "chk_ffdd1ba2907c067a": [5, 7],     # p. 43: Whitefly & Red spider mites biology
    "chk_da0ce08d9c438885": [5],        # p. 44: Red spider mites symptoms & predators
    "chk_c4f6150ff08a1801": [4],        # p. 49: Septoria leaf spot
    "chk_092298e4b192222e": [1],        # p. 50: Early blight
    "chk_8206acd0ce32de91": [0],        # p. 51: Bacterial leaf spot
    "chk_41cc807cdc55f49f": [7, 8],     # p. 52: Leaf curl & Mosaic symptoms
    "chk_b2716d0fb6ff16e8": [8],        # p. 53: Mosaic survival & mechanical spread
    # TNAU 9.pdf (4 retained chunks — tomato/vegetable pages 21-24 only)
    "chk_2a5731386774edba": [4],        # p. 21: Leaf spots incl. Tomato Septoria lycopersici
    "chk_62597a158e250c06": [7],        # p. 22: Whitefly-transmitted Leaf curl (excludes Mosaic)
    "chk_03970f8709028f6e": [1, 2],     # p. 23: DISEASES OF TOMATO (Early blight & Late blight)
    "chk_6a062807a4e3cc24": [2],        # p. 24: Late blight management
}

TOTAL_AUDIT_CANDIDATES = len(APPROVED_CHUNK_TAGS) + len(EXCLUDED_CANDIDATE_IDS)


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _validate_tag_mapping(
    tag_map: Mapping[str, List[int]],
    excluded_ids: Set[str],
    unsupported_classes: Set[int],
) -> None:
    overlap = set(tag_map.keys()) & excluded_ids
    if overlap:
        raise KnowledgeValidationError(
            f"Excluded chunk ID(s) cannot be retained: {sorted(overlap)}"
        )

    num_classes = len(CLASS_NAMES)
    for cid, indices in tag_map.items():
        if not indices:
            raise KnowledgeValidationError(f"Empty class tag list for chunk '{cid}'.")
        if len(indices) != len(set(indices)):
            raise KnowledgeValidationError(f"Duplicate class index for chunk '{cid}'.")
        for idx in indices:
            if not isinstance(idx, int) or isinstance(idx, bool) or not 0 <= idx < num_classes:
                raise KnowledgeValidationError(
                    f"Invalid class index {idx!r} for chunk '{cid}'; expected 0..{num_classes - 1}."
                )
            if idx in unsupported_classes:
                raise KnowledgeValidationError(
                    f"Unsupported local class index {idx} cannot be tagged on chunk '{cid}'."
                )


def curate_chunks(
    input_path: Path,
    output_path: Path,
    tag_map: Mapping[str, List[int]] = APPROVED_CHUNK_TAGS,
    excluded_ids: Set[str] = EXCLUDED_CANDIDATE_IDS,
    unsupported_classes: Set[int] = UNSUPPORTED_LOCAL_CLASSES,
) -> Tuple[List[KnowledgeChunk], Dict[str, object]]:
    """Filter and re-tag approved chunks deterministically without touching input_path."""
    in_resolved = input_path.resolve()
    out_resolved = output_path.resolve()
    if in_resolved == out_resolved:
        raise KnowledgeValidationError(
            "Output path must differ from input chunks.jsonl to preserve original data."
        )
    if not input_path.is_file():
        raise KnowledgeValidationError(f"Input chunks file not found: {input_path}")

    _validate_tag_mapping(
        tag_map=tag_map,
        excluded_ids=excluded_ids,
        unsupported_classes=unsupported_classes,
    )

    original_sha_before = _file_sha256(input_path)
    original_chunks = load_chunks_jsonl(input_path)

    # Guard against duplicate chunk IDs in original input.
    seen_input_ids: Set[str] = set()
    by_id: Dict[str, KnowledgeChunk] = {}
    for chunk in original_chunks:
        if chunk.chunk_id in seen_input_ids:
            raise KnowledgeValidationError(
                f"Duplicate chunk_id detected in input: '{chunk.chunk_id}'."
            )
        seen_input_ids.add(chunk.chunk_id)
        by_id[chunk.chunk_id] = chunk

    curated: List[KnowledgeChunk] = []
    missing_ids = [cid for cid in tag_map if cid not in by_id]
    if missing_ids:
        raise KnowledgeValidationError(
            f"Approved chunk ID(s) missing from input file: {sorted(missing_ids)}"
        )

    for cid, new_indices in tag_map.items():
        original = by_id[cid]
        if not original.source_id.strip():
            raise KnowledgeValidationError(f"Chunk '{cid}' is missing source_id provenance.")
        if not original.section_or_page.strip():
            raise KnowledgeValidationError(
                f"Chunk '{cid}' is missing section_or_page provenance."
            )

        sorted_indices = sorted(new_indices)
        updated = KnowledgeChunk(
            chunk_id=original.chunk_id,
            source_id=original.source_id,
            source_title=original.source_title,
            publisher=original.publisher,
            source_url=original.source_url,
            publication_date=original.publication_date,
            retrieval_date=original.retrieval_date,
            license=original.license,
            storage_permission=original.storage_permission,
            class_indices=sorted_indices,
            class_names=[CLASS_NAMES[i] for i in sorted_indices],
            section_or_page=original.section_or_page,
            chunk_index=original.chunk_index,
            text=original.text,
            char_count=original.char_count,
            word_count=original.word_count,
            content_sha256=original.content_sha256,
        )
        curated.append(updated)

    # Deterministic order: source_id, chunk_index, chunk_id.
    curated.sort(key=lambda c: (c.source_id, c.chunk_index, c.chunk_id))
    write_chunks_jsonl(curated, output_path)

    original_sha_after = _file_sha256(input_path)
    if original_sha_before != original_sha_after:
        raise KnowledgeValidationError("Original chunks.jsonl changed unexpectedly!")

    per_class = {
        idx: sum(1 for c in curated if idx in c.class_indices)
        for idx in range(len(CLASS_NAMES))
    }
    excluded_count = len(original_chunks) - len(curated)

    summary: Dict[str, object] = {
        "original_count": len(original_chunks),
        "candidate_count": len(tag_map) + len(excluded_ids),
        "retained_count": len(curated),
        "excluded_count": excluded_count,
        "original_sha256": original_sha_before,
        "original_unchanged": original_sha_before == original_sha_after,
        "per_class_coverage": per_class,
        "source_counts": {
            sid: sum(1 for c in curated if c.source_id == sid)
            for sid in sorted({c.source_id for c in curated})
        },
    }
    return curated, summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build curated tomato-only chunks_tomato_curated.jsonl from chunks.jsonl."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "chunks.jsonl",
        help="Original complete chunks.jsonl (read-only).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "chunks_tomato_curated.jsonl",
        help="Destination path for curated tomato chunks JSONL.",
    )
    args = parser.parse_args()

    curated, summary = curate_chunks(input_path=args.input, output_path=args.output)
    print("Curated tomato knowledge chunks written successfully.")
    print(f"Original count       : {summary['original_count']}")
    print(f"Audit candidates     : {summary['candidate_count']}")
    print(f"Retained count       : {summary['retained_count']}")
    print(f"Excluded count       : {summary['excluded_count']}")
    print(f"Original SHA-256     : {summary['original_sha256']}")
    print(f"Original unchanged   : {summary['original_unchanged']}")
    print(f"By source            : {summary['source_counts']}")
    print(f"Output file          : {args.output}")
    print("\nPer-class coverage (multi-label chunks counted in each supported class):")
    for idx, name in enumerate(CLASS_NAMES):
        cnt = summary["per_class_coverage"][idx]
        print(f"  [{idx}] {name} ({READABLE_DISEASE_NAMES[name]}): {cnt}")
    print("\nRetained chunk IDs & tags:")
    for c in curated:
        print(
            f"  {c.chunk_id} | {c.source_id} | {c.section_or_page} | "
            f"class_indices={c.class_indices}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
