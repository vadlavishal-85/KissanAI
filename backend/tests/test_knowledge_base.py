"""Tests for KisanAI Phase 2 agricultural knowledge base and document processing."""

import json
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Optional

import pytest
from pydantic import ValidationError
from pypdf import PdfWriter

from app.core.config import PROJECT_ROOT
from app.models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES
from app.schemas.knowledge import (
    DiseaseKnowledgeBase,
    DiseaseKnowledgeRecord,
    KnowledgeChunk,
    SourceRecord,
    SourceRegistry,
)
from app.services.knowledge_base import (
    CorruptedDocumentError,
    DuplicateDocumentError,
    EmptyDocumentError,
    KnowledgeValidationError,
    ScannedPdfError,
    build_knowledge_base,
    chunk_document,
    compute_file_sha256,
    extract_document,
    load_chunks_jsonl,
    validate_knowledge_base,
    write_chunks_jsonl,
)


@pytest.fixture
def work_dir() -> Iterator[Path]:
    """Provide an isolated ordinary directory without pytest's tmp_path symlink helper."""
    with tempfile.TemporaryDirectory(prefix="kisanai_kb_test_") as temp_dir:
        yield Path(temp_dir)


def _write_minimal_text_pdf(output_path: Path, page_texts: list[str]) -> None:
    """Create a valid PDF with embedded Helvetica text streams using pure Python + pypdf."""
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = add_obj(b"")  # placeholder
    pages_id = add_obj(b"")  # placeholder
    font_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []

    for text in page_texts:
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_data = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
        content_id = add_obj(
            f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream"
        )
        page_id = add_obj(
            (
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")

    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{idx} 0 obj\n".encode("ascii"))
        buf.extend(body)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        buf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    output_path.write_bytes(bytes(buf))


def _make_source(
    source_id: str = "test_source",
    local_filename: Optional[str] = "sample.txt",
    covered_class_indices: Optional[list[int]] = None,
    file_sha256: Optional[str] = None,
    storage_permission: str = "local_only_no_git",
) -> SourceRecord:
    return SourceRecord(
        source_id=source_id,
        title="Test Agricultural Advisory Bulletin",
        publisher="Test Institute",
        source_type="icar",
        region_relevance="india",
        url="https://example.org/advisory",
        local_filename=local_filename,
        file_sha256=file_sha256,
        publication_date="2025-01-15",
        retrieval_date="2026-12-25",
        license="CC BY 4.0",
        storage_permission=storage_permission,  # type: ignore[arg-type]
        covered_class_indices=covered_class_indices or [1, 2],
        reliability_tier="high",
        reliability_notes="Synthetic test fixture record only.",
    )


def _make_draft_records() -> list[dict]:
    records = []
    categories = [
        "bacterial",
        "fungal",
        "oomycete",
        "fungal",
        "fungal",
        "pest",
        "fungal",
        "viral",
        "viral",
        "healthy",
    ]
    for idx, class_name in enumerate(CLASS_NAMES):
        records.append(
            {
                "class_index": idx,
                "class_name": class_name,
                "disease_name": READABLE_DISEASE_NAMES[class_name],
                "category": categories[idx],
                "evidence_notes": "Draft test record awaiting verification.",
                "disclaimer": "Not a guaranteed diagnosis; consult an agricultural expert.",
            }
        )
    return records


def test_real_repository_knowledge_base_validates() -> None:
    """Committed metadata and disease records must validate with or without local chunks."""
    sources_path = PROJECT_ROOT / "data" / "documents" / "metadata" / "sources.json"
    diseases_path = PROJECT_ROOT / "data" / "documents" / "structured" / "tomato_diseases.json"
    chunks_path = PROJECT_ROOT / "data" / "documents" / "processed" / "chunks.jsonl"

    summary = validate_knowledge_base(
        sources_path=sources_path,
        diseases_path=diseases_path,
        chunks_path=chunks_path,
    )
    assert summary["source_count"] >= 18
    assert summary["disease_record_count"] == 10
    assert sum(summary["status_counts"].values()) == 10
    assert summary["status_counts"]["verified"] == 0
    assert all(rec["source_ref_count"] >= 1 for rec in summary["records"])
    if chunks_path.is_file():
        assert summary["chunk_count"] > 0
    else:
        assert summary["chunk_count"] == 0
        print("Local chunks.jsonl not present; validated committed metadata and records only.")


def test_fresh_clone_validates_without_local_chunks(work_dir: Path) -> None:
    """Validator must succeed on a fresh clone lacking Git-ignored local artifacts."""
    src_sources = PROJECT_ROOT / "data" / "documents" / "metadata" / "sources.json"
    src_diseases = PROJECT_ROOT / "data" / "documents" / "structured" / "tomato_diseases.json"

    clone_sources = work_dir / "data" / "documents" / "metadata" / "sources.json"
    clone_diseases = work_dir / "data" / "documents" / "structured" / "tomato_diseases.json"
    absent_chunks = work_dir / "data" / "documents" / "processed" / "chunks.jsonl"

    clone_sources.parent.mkdir(parents=True)
    clone_diseases.parent.mkdir(parents=True)
    shutil.copy2(src_sources, clone_sources)
    shutil.copy2(src_diseases, clone_diseases)

    assert not absent_chunks.exists()
    summary = validate_knowledge_base(
        sources_path=clone_sources,
        diseases_path=clone_diseases,
        chunks_path=absent_chunks,
    )
    assert summary["source_count"] >= 18
    assert summary["disease_record_count"] == 10
    assert sum(summary["status_counts"].values()) == 10
    assert summary["status_counts"]["verified"] == 0
    assert all(rec["source_ref_count"] >= 1 for rec in summary["records"])
    assert summary["chunk_count"] == 0


def test_valid_txt_extraction_and_heading_sections(work_dir: Path) -> None:
    """TXT/MD extraction should normalize Unicode, clean hyphenations, and keep headings."""
    doc_path = work_dir / "notes.md"
    doc_path.write_text(
        "# Symptoms\r\nLeaves show con-\ncentric spots.\r\n\r\n\r\n# Prevention\r\nRotate crops.\n",
        encoding="utf-8",
    )

    extracted = extract_document(doc_path)
    assert len(extracted.file_sha256) == 64
    assert [s.section_or_page for s in extracted.sections] == ["Symptoms", "Prevention"]
    assert "concentric spots." in extracted.sections[0].text
    assert "Rotate crops." in extracted.sections[1].text


def test_valid_pdf_extraction_preserves_page_numbers(work_dir: Path) -> None:
    """PDF extraction must retain page-level provenance labels."""
    pdf_path = work_dir / "bulletin.pdf"
    _write_minimal_text_pdf(
        pdf_path,
        [
            "Tomato early blight advisory page one.",
            "Sanitation and crop rotation guidance page two.",
        ],
    )

    extracted = extract_document(pdf_path)
    assert [s.section_or_page for s in extracted.sections] == ["page 1", "page 2"]
    assert "early blight" in extracted.sections[0].text.lower()
    assert "crop rotation" in extracted.sections[1].text.lower()


def test_empty_documents_rejected(work_dir: Path) -> None:
    """Zero-byte and whitespace-only documents must raise EmptyDocumentError."""
    zero_txt = work_dir / "empty.txt"
    zero_txt.write_bytes(b"")
    with pytest.raises(EmptyDocumentError):
        extract_document(zero_txt)

    blank_txt = work_dir / "blank.txt"
    blank_txt.write_text("   \n\t\r\n  ", encoding="utf-8")
    with pytest.raises(EmptyDocumentError):
        extract_document(blank_txt)

    zero_pdf = work_dir / "empty.pdf"
    zero_pdf.write_bytes(b"")
    with pytest.raises(EmptyDocumentError):
        extract_document(zero_pdf)


def test_corrupted_pdf_and_invalid_utf8_rejected(work_dir: Path) -> None:
    """Corrupted PDFs and invalid UTF-8 text files must raise CorruptedDocumentError."""
    bad_pdf = work_dir / "broken.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\nnot-a-valid-pdf-stream\n%%EOF")
    with pytest.raises(CorruptedDocumentError):
        extract_document(bad_pdf)

    bad_txt = work_dir / "bad_encoding.txt"
    bad_txt.write_bytes(b"\xff\xfe\xfa\xfb")
    with pytest.raises(CorruptedDocumentError):
        extract_document(bad_txt)


def test_scanned_only_pdf_rejected_without_ocr(work_dir: Path) -> None:
    """A valid PDF with blank/image-only pages (no embedded text) must raise ScannedPdfError."""
    scanned_pdf = work_dir / "scanned.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with scanned_pdf.open("wb") as handle:
        writer.write(handle)

    with pytest.raises(ScannedPdfError):
        extract_document(scanned_pdf)


def test_metadata_preservation_and_deterministic_chunk_ids(work_dir: Path) -> None:
    """Chunks must retain complete source metadata and yield identical IDs across runs."""
    doc_path = work_dir / "sample.txt"
    paragraph = " ".join(["tomato"] * 200)
    doc_path.write_text(f"# Overview\n{paragraph}\n\n{paragraph}\n", encoding="utf-8")

    extracted = extract_document(doc_path)
    source = _make_source(covered_class_indices=[1, 2])

    first_run = chunk_document(extracted, source, target_words=220, overlap_words=30)
    second_run = chunk_document(extracted, source, target_words=220, overlap_words=30)

    assert len(first_run) >= 2
    assert [c.chunk_id for c in first_run] == [c.chunk_id for c in second_run]
    assert [c.content_sha256 for c in first_run] == [c.content_sha256 for c in second_run]

    chunk = first_run[0]
    assert chunk.source_id == source.source_id
    assert chunk.source_title == source.title
    assert chunk.publisher == source.publisher
    assert chunk.source_url == source.url
    assert chunk.publication_date == source.publication_date
    assert chunk.retrieval_date == source.retrieval_date
    assert chunk.license == source.license
    assert chunk.storage_permission == source.storage_permission
    assert chunk.class_indices == [1, 2]
    assert chunk.class_names == [CLASS_NAMES[1], CLASS_NAMES[2]]
    assert chunk.section_or_page == "Overview"
    assert chunk.char_count == len(chunk.text)
    assert chunk.word_count == len(chunk.text.split())

    # Round-trip JSONL persistence check
    out_jsonl = work_dir / "chunks.jsonl"
    write_chunks_jsonl(first_run, out_jsonl)
    reloaded = load_chunks_jsonl(out_jsonl)
    assert reloaded == first_run


def test_duplicate_detection_registry_and_build(work_dir: Path) -> None:
    """Duplicate SHA-256 documents must fail both registry validation and build."""
    raw_dir = work_dir / "raw"
    processed_dir = work_dir / "processed"
    raw_dir.mkdir()

    content = "# Early Blight\nDistinct lesion management note.\n"
    (raw_dir / "doc_a.txt").write_text(content, encoding="utf-8")
    (raw_dir / "doc_b.txt").write_text(content, encoding="utf-8")
    digest = compute_file_sha256(raw_dir / "doc_a.txt")

    with pytest.raises(ValidationError):
        SourceRegistry(
            sources=[
                _make_source(source_id="src_a", local_filename="doc_a.txt", file_sha256=digest),
                _make_source(source_id="src_b", local_filename="doc_b.txt", file_sha256=digest),
            ]
        )

    sources_path = work_dir / "sources.json"
    registry = SourceRegistry(
        sources=[
            _make_source(source_id="src_a", local_filename="doc_a.txt"),
            _make_source(source_id="src_b", local_filename="doc_b.txt"),
        ]
    )
    sources_path.write_text(registry.model_dump_json(), encoding="utf-8")

    with pytest.raises(DuplicateDocumentError):
        build_knowledge_base(sources_path=sources_path, raw_dir=raw_dir, processed_dir=processed_dir)


def test_invalid_class_identifiers_rejected() -> None:
    """Out-of-range, renamed, or reordered class identifiers must fail validation."""
    with pytest.raises(ValidationError):
        _make_source(covered_class_indices=[10])

    with pytest.raises(ValidationError):
        DiseaseKnowledgeRecord(
            class_index=1,
            class_name="Tomato___Wrong_name",
            disease_name="Early Blight",
            category="fungal",
            evidence_notes="Invalid class name test.",
            disclaimer="Not a guaranteed diagnosis; consult an agricultural expert.",
        )

    with pytest.raises(ValidationError):
        DiseaseKnowledgeRecord(
            class_index=1,
            class_name=CLASS_NAMES[1],
            disease_name="Renamed Blight",
            category="fungal",
            evidence_notes="Invalid readable name test.",
            disclaimer="Not a guaranteed diagnosis; consult an agricultural expert.",
        )

    records = _make_draft_records()
    records[0], records[1] = records[1], records[0]
    with pytest.raises(ValidationError):
        DiseaseKnowledgeBase(records=records)  # type: ignore[arg-type]


def test_missing_source_references_and_unsafe_paths_rejected(work_dir: Path) -> None:
    """Missing source_refs, dangling source_id links, and path traversal must fail."""
    with pytest.raises(ValidationError):
        DiseaseKnowledgeRecord(
            class_index=1,
            class_name=CLASS_NAMES[1],
            disease_name=READABLE_DISEASE_NAMES[CLASS_NAMES[1]],
            category="fungal",
            short_description="Sample",
            visible_symptoms=["Sample"],
            prevention_and_cultural_management=["Sample"],
            when_to_consult_expert=["Sample"],
            source_refs=[],
            review_status="verified",
            evidence_notes="Should fail without sources.",
            disclaimer="Not a guaranteed diagnosis; consult an agricultural expert.",
        )

    with pytest.raises(ValidationError):
        _make_source(local_filename="../outside.pdf")

    with pytest.raises(ValidationError):
        SourceRecord(
            source_id="bad_url",
            title="Bad URL Source",
            publisher="Test",
            source_type="other",
            region_relevance="global",
            url="file:///etc/passwd",
            retrieval_date="2026-12-25",
            license="Unknown",
            storage_permission="metadata_and_citation_only",
            covered_class_indices=[0],
            reliability_tier="medium",
            reliability_notes="Unsafe URL scheme test.",
        )

    # Dangling source_ref in tomato_diseases.json
    sources_path = work_dir / "sources.json"
    diseases_path = work_dir / "diseases.json"
    sources_path.write_text(SourceRegistry(sources=[_make_source()]).model_dump_json(), encoding="utf-8")
    records = _make_draft_records()
    records[1]["source_refs"] = [
        {"source_id": "nonexistent_source", "section_or_page": "page 1"}
    ]
    records[1]["review_status"] = "partially_verified"
    diseases_path.write_text(json.dumps({"schema_version": "1.0.0", "records": records}), encoding="utf-8")

    with pytest.raises(KnowledgeValidationError, match="nonexistent_source"):
        validate_knowledge_base(sources_path=sources_path, diseases_path=diseases_path)


def test_chunk_integrity_validation_catches_tampering(work_dir: Path) -> None:
    """Modified chunk text or mismatched metadata must fail KnowledgeChunk validation."""
    doc_path = work_dir / "sample.txt"
    doc_path.write_text("# Notes\nClean tomato leaf observation text.\n", encoding="utf-8")
    chunk = chunk_document(extract_document(doc_path), _make_source())[0]

    tampered = chunk.model_dump()
    tampered["text"] = "Tampered content"
    with pytest.raises(ValidationError):
        KnowledgeChunk.model_validate(tampered)
