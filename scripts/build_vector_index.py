"""CLI script to build or rebuild KisanAI's persistent ChromaDB vector index.

NOTE: This script does NOT auto-download embedding model weights. Ensure
`intfloat/multilingual-e5-small` is downloaded into the configured local
model directory before running this script.
"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.services.embedding_service import (  # noqa: E402
    EmbeddingModelNotFoundError,
    EmbeddingService,
)
from app.services.knowledge_base import (  # noqa: E402
    KnowledgeValidationError,
    load_chunks_jsonl,
)
from app.services.vector_store import ChromaVectorStore  # noqa: E402


def build_index(
    chunks_path: Path,
    persist_dir: Path,
    collection_name: str,
    batch_size: int = 32,
    rebuild: bool = False,
) -> int:
    """Validate chunks, embed passages locally, and upsert into ChromaDB."""
    if not chunks_path.is_file():
        print(f"[ERROR] Chunks file not found: {chunks_path}")
        print("Build local chunks first via scripts/build_knowledge_base.py.")
        return 1

    try:
        chunks = load_chunks_jsonl(chunks_path)
    except KnowledgeValidationError as exc:
        print(f"[ERROR] Chunk validation failed: {exc}")
        return 1

    if not chunks:
        print("No chunks found in chunks.jsonl; nothing to index.")
        return 0

    # Deduplicate / reject duplicate chunk IDs before touching the index.
    seen_ids: set[str] = set()
    unique_chunks = []
    skipped = 0
    for chunk in chunks:
        if chunk.chunk_id in seen_ids:
            print(f"[WARNING] Skipping duplicate chunk_id: {chunk.chunk_id}")
            skipped += 1
            continue
        seen_ids.add(chunk.chunk_id)
        unique_chunks.append(chunk)

    embedder = EmbeddingService()
    # Verify local embedding model presence BEFORE modifying or resetting ChromaDB.
    try:
        embedder._ensure_local_model_present()
    except EmbeddingModelNotFoundError as exc:
        print(f"[ERROR] {exc}")
        return 1

    store = ChromaVectorStore(
        persist_dir=persist_dir,
        collection_name=collection_name,
        distance_metric=settings.CHROMA_DISTANCE_METRIC,
    )
    try:
        existing_count = store.count()
        if existing_count > 0 and not rebuild:
            print(
                f"[ERROR] Collection '{collection_name}' already contains {existing_count} "
                "record(s). Pass --rebuild explicitly to reset and rebuild the index."
            )
            return 1

        if rebuild:
            print(f"Resetting collection '{collection_name}'...")
            store.reset_collection()

        inserted = 0
        failed = 0
        total = len(unique_chunks)
        print(f"Indexing {total} unique chunk(s) in batches of {batch_size}...")

        for start in range(0, total, batch_size):
            batch = unique_chunks[start : start + batch_size]
            try:
                embeddings = embedder.embed_documents(
                    [chunk.text for chunk in batch],
                    batch_size=batch_size,
                )
                count = store.upsert_chunks(batch, embeddings, batch_size=batch_size)
                inserted += count
                print(f"  Processed {min(start + len(batch), total)}/{total} chunk(s)...")
            except Exception as exc:
                failed += len(batch)
                print(f"[ERROR] Failed batch starting at index {start}: {exc}")

        print("\n=== Vector Index Build Summary ===")
        print(f"Total chunks read : {len(chunks)}")
        print(f"Inserted/upserted : {inserted}")
        print(f"Skipped duplicates: {skipped}")
        print(f"Failed            : {failed}")
        print(f"Collection count  : {store.count()}")
        return 0 if failed == 0 else 1
    finally:
        store.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build or rebuild KisanAI's persistent ChromaDB vector index."
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=PROJECT_ROOT / "data" / "documents" / "processed" / "chunks.jsonl",
        help="Path to validated chunks.jsonl input file.",
    )
    parser.add_argument(
        "--persist-dir",
        type=Path,
        default=settings.resolved_chroma_persist_dir(),
        help="Persistent ChromaDB storage directory.",
    )
    parser.add_argument(
        "--collection",
        type=str,
        default=settings.CHROMA_COLLECTION_NAME,
        help="ChromaDB collection name.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Batch size for embedding generation and upsert.",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Explicitly delete and rebuild an existing non-empty collection.",
    )
    args = parser.parse_args()
    return build_index(
        chunks_path=args.chunks,
        persist_dir=args.persist_dir,
        collection_name=args.collection,
        batch_size=args.batch_size,
        rebuild=args.rebuild,
    )


if __name__ == "__main__":
    raise SystemExit(main())
