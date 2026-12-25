"""CLI script to validate KisanAI's agricultural knowledge base metadata and records."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.knowledge_base import validate_knowledge_base  # noqa: E402


def main() -> int:
    sources_path = PROJECT_ROOT / "data" / "documents" / "metadata" / "sources.json"
    diseases_path = PROJECT_ROOT / "data" / "documents" / "structured" / "tomato_diseases.json"
    chunks_path = PROJECT_ROOT / "data" / "documents" / "processed" / "chunks.jsonl"

    summary = validate_knowledge_base(
        sources_path=sources_path,
        diseases_path=diseases_path,
        chunks_path=chunks_path,
    )

    print("Knowledge base validation PASSED.")
    print(f"Registered sources : {summary['source_count']}")
    print(f"Disease records    : {summary['disease_record_count']}")
    print(f"Processed chunks   : {summary['chunk_count']}")
    print(f"Review status      : {summary['status_counts']}")
    print("\nPer-class status:")
    for item in summary["records"]:
        print(
            f"  [{item['class_index']}] {item['class_name']} "
            f"({item['disease_name']}) - status={item['review_status']}, "
            f"source_refs={item['source_ref_count']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
