"""CLI script to extract, clean, chunk, and validate KisanAI knowledge base documents."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.knowledge_base import build_knowledge_base  # noqa: E402


def main() -> int:
    sources_path = PROJECT_ROOT / "data" / "documents" / "metadata" / "sources.json"
    raw_dir = PROJECT_ROOT / "data" / "documents" / "raw"
    processed_dir = PROJECT_ROOT / "data" / "documents" / "processed"

    chunks, warnings = build_knowledge_base(
        sources_path=sources_path,
        raw_dir=raw_dir,
        processed_dir=processed_dir,
    )

    for warning in warnings:
        print(f"[WARNING] {warning}")

    if chunks:
        print(
            f"Built {len(chunks)} validated chunk(s) at "
            f"{processed_dir / 'chunks.jsonl'}."
        )
    else:
        print(
            "No local raw source documents were processed; "
            "chunks.jsonl was not created."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
