"""Deterministic extraction, cleaning, chunking, and validation for KisanAI's knowledge base."""

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from pydantic import ValidationError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from ..schemas.knowledge import (
    DiseaseKnowledgeBase,
    DiseaseKnowledgeRecord,
    KnowledgeChunk,
    SourceRecord,
    SourceRegistry,
)

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}
_HEADING_PATTERN = re.compile(r"^(#{1,6}\s+.+|[A-Z][A-Za-z0-9\s/()'-]{2,60}:)$")
_HYPHEN_LINEBREAK_PATTERN = re.compile(r"([A-Za-z])-\n([A-Za-z])")
_MULTI_NEWLINE_PATTERN = re.compile(r"\n{3,}")
_MULTI_SPACE_PATTERN = re.compile(r"[ \t\f\v]+")


class DocumentProcessingError(RuntimeError):
    """Base error for agricultural document ingestion failures."""


class EmptyDocumentError(DocumentProcessingError):
    """Raised when a document is empty or contains only whitespace."""


class CorruptedDocumentError(DocumentProcessingError):
    """Raised when a PDF or text document cannot be read or decoded."""


class ScannedPdfError(DocumentProcessingError):
    """Raised when a PDF contains pages but no embedded extractable text (OCR disabled)."""


class DuplicateDocumentError(DocumentProcessingError):
    """Raised when two registered input documents share identical SHA-256 content."""


class KnowledgeValidationError(ValueError):
    """Raised when cross-file knowledge base validation or traceability fails."""


@dataclass(frozen=True)
class ExtractedSection:
    """Cleaned text segment retaining page or section provenance."""

    section_or_page: str
    text: str


@dataclass(frozen=True)
class ExtractedDocument:
    """Result of extracting and cleaning a single source document."""

    file_path: Path
    file_sha256: str
    sections: List[ExtractedSection]

    @property
    def full_text(self) -> str:
        return "\n\n".join(s.text for s in self.sections)


def compute_file_sha256(file_path: Path) -> str:
    """Return the lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_text_sha256(text: str) -> str:
    """Return the lowercase SHA-256 hex digest of UTF-8 encoded text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_chunk_id(source_id: str, section_or_page: str, chunk_index: int) -> str:
    """Compute a deterministic chunk identifier from source provenance."""
    raw = f"{source_id}|{section_or_page}|{chunk_index}".encode("utf-8")
    return f"chk_{hashlib.sha256(raw).hexdigest()[:16]}"


def clean_text(raw_text: str) -> str:
    """Normalize Unicode, line endings, hyphenations, and excess whitespace."""
    if not raw_text:
        return ""
    text = unicodedata.normalize("NFC", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = _HYPHEN_LINEBREAK_PATTERN.sub(r"\1\2", text)
    cleaned_lines = [_MULTI_SPACE_PATTERN.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(cleaned_lines)
    text = _MULTI_NEWLINE_PATTERN.sub("\n\n", text)
    return text.strip()


def _extract_text_file(file_path: Path) -> List[ExtractedSection]:
    try:
        raw = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise CorruptedDocumentError(
            f"Text document '{file_path.name}' is not valid UTF-8."
        ) from exc
    except OSError as exc:
        raise CorruptedDocumentError(f"Could not read '{file_path.name}': {exc}") from exc

    cleaned = clean_text(raw)
    if not cleaned:
        raise EmptyDocumentError(f"Text document '{file_path.name}' is empty.")

    # Split Markdown/text into logical heading sections when headings exist.
    sections: List[ExtractedSection] = []
    current_label = "section 1"
    current_lines: List[str] = []
    section_counter = 1

    for line in cleaned.split("\n"):
        if _HEADING_PATTERN.match(line.strip()):
            body = clean_text("\n".join(current_lines))
            if body:
                sections.append(ExtractedSection(section_or_page=current_label, text=body))
                section_counter += 1
            heading_text = line.lstrip("#").strip().rstrip(":")
            current_label = heading_text or f"section {section_counter}"
            current_lines = [line]
        else:
            current_lines.append(line)

    trailing = clean_text("\n".join(current_lines))
    if trailing:
        sections.append(ExtractedSection(section_or_page=current_label, text=trailing))

    if not sections:
        raise EmptyDocumentError(f"Text document '{file_path.name}' yielded no usable text.")
    return sections


def _extract_pdf_file(file_path: Path) -> List[ExtractedSection]:
    try:
        reader = PdfReader(str(file_path))
        if reader.is_encrypted:
            raise CorruptedDocumentError(
                f"PDF document '{file_path.name}' is encrypted and cannot be extracted."
            )
        page_count = len(reader.pages)
    except CorruptedDocumentError:
        raise
    except (PdfReadError, OSError, ValueError, Exception) as exc:
        raise CorruptedDocumentError(
            f"PDF document '{file_path.name}' is corrupted or unreadable."
        ) from exc

    if page_count == 0:
        raise EmptyDocumentError(f"PDF document '{file_path.name}' contains no pages.")

    sections: List[ExtractedSection] = []
    for page_num, page in enumerate(reader.pages, start=1):
        try:
            page_raw = page.extract_text() or ""
        except Exception as exc:
            raise CorruptedDocumentError(
                f"Failed extracting text from page {page_num} of '{file_path.name}'."
            ) from exc
        cleaned = clean_text(page_raw)
        if cleaned:
            sections.append(ExtractedSection(section_or_page=f"page {page_num}", text=cleaned))

    if not sections:
        raise ScannedPdfError(
            f"PDF document '{file_path.name}' has {page_count} page(s) but no embedded text. "
            "It may be a scanned PDF; OCR is intentionally out of scope for Phase 2."
        )
    return sections


def extract_document(file_path: Path) -> ExtractedDocument:
    """Validate, hash, and extract cleaned text sections from a PDF, TXT, or MD file."""
    path = Path(file_path)
    if not path.is_file():
        raise CorruptedDocumentError(f"Document file not found: {path.name}")

    if path.stat().st_size == 0:
        raise EmptyDocumentError(f"Document '{path.name}' is empty (0 bytes).")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentProcessingError(
            f"Unsupported document extension '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )

    file_sha256 = compute_file_sha256(path)
    if ext == ".pdf":
        sections = _extract_pdf_file(path)
    else:
        sections = _extract_text_file(path)

    return ExtractedDocument(file_path=path, file_sha256=file_sha256, sections=sections)


def _split_paragraphs_into_chunks(
    text: str,
    target_words: int = 350,
    overlap_words: int = 50,
    max_words: int = 500,
) -> List[str]:
    """Split text along paragraph boundaries with bounded word-level overlap."""
    if target_words < 10:
        raise ValueError("target_words must be at least 10.")
    if overlap_words < 0 or overlap_words >= target_words:
        raise ValueError("overlap_words must satisfy 0 <= overlap_words < target_words.")
    if max_words < target_words:
        raise ValueError("max_words must be >= target_words.")

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        return []

    # Break any single oversized paragraph into word-window slices.
    normalized_units: List[str] = []
    for para in paragraphs:
        words = para.split()
        if len(words) <= max_words:
            normalized_units.append(para)
        else:
            step = max(target_words - overlap_words, 1)
            for start in range(0, len(words), step):
                window = words[start : start + target_words]
                if window:
                    normalized_units.append(" ".join(window))
                if start + target_words >= len(words):
                    break

    chunks: List[str] = []
    buffer_units: List[str] = []
    buffer_words = 0

    for unit in normalized_units:
        unit_words = len(unit.split())
        if buffer_units and buffer_words + unit_words > target_words:
            chunks.append(clean_text("\n\n".join(buffer_units)))
            if overlap_words > 0:
                tail_words = chunks[-1].split()[-overlap_words:]
                overlap_text = " ".join(tail_words)
                buffer_units = [overlap_text]
                buffer_words = len(tail_words)
            else:
                buffer_units = []
                buffer_words = 0

        buffer_units.append(unit)
        buffer_words += unit_words

    if buffer_units:
        chunks.append(clean_text("\n\n".join(buffer_units)))

    return [c for c in chunks if c]


def chunk_document(
    extracted: ExtractedDocument,
    source: SourceRecord,
    target_words: int = 350,
    overlap_words: int = 50,
    max_words: int = 500,
) -> List[KnowledgeChunk]:
    """Convert an extracted document into validated, traceable KnowledgeChunk objects."""
    from ..models.efficientnet_classifier import CLASS_NAMES

    chunks: List[KnowledgeChunk] = []
    class_indices = list(source.covered_class_indices)
    class_names = [CLASS_NAMES[i] for i in class_indices]
    global_chunk_index = 0

    for section in extracted.sections:
        piece_texts = _split_paragraphs_into_chunks(
            section.text,
            target_words=target_words,
            overlap_words=overlap_words,
            max_words=max_words,
        )
        for piece in piece_texts:
            content_hash = compute_text_sha256(piece)
            chunk = KnowledgeChunk(
                chunk_id=compute_chunk_id(
                    source_id=source.source_id,
                    section_or_page=section.section_or_page,
                    chunk_index=global_chunk_index,
                ),
                source_id=source.source_id,
                source_title=source.title,
                publisher=source.publisher,
                source_url=source.url,
                publication_date=source.publication_date,
                retrieval_date=source.retrieval_date,
                license=source.license,
                storage_permission=source.storage_permission,
                class_indices=class_indices,
                class_names=class_names,
                section_or_page=section.section_or_page,
                chunk_index=global_chunk_index,
                text=piece,
                char_count=len(piece),
                word_count=len(piece.split()),
                content_sha256=content_hash,
            )
            chunks.append(chunk)
            global_chunk_index += 1

    return chunks


def load_source_registry(sources_path: Path) -> SourceRegistry:
    """Load and Pydantic-validate sources.json."""
    try:
        payload = json.loads(sources_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise KnowledgeValidationError(f"Failed reading source registry: {exc}") from exc
    return SourceRegistry.model_validate(payload)


def load_disease_knowledge_base(diseases_path: Path) -> DiseaseKnowledgeBase:
    """Load and Pydantic-validate tomato_diseases.json."""
    try:
        payload = json.loads(diseases_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise KnowledgeValidationError(f"Failed reading disease knowledge base: {exc}") from exc
    return DiseaseKnowledgeBase.model_validate(payload)


def load_chunks_jsonl(chunks_path: Path) -> List[KnowledgeChunk]:
    """Load and Pydantic-validate KnowledgeChunk records from a JSONL file."""
    chunks: List[KnowledgeChunk] = []
    try:
        lines = chunks_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise KnowledgeValidationError(f"Failed reading chunks file: {exc}") from exc

    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            payload = json.loads(stripped)
            chunks.append(KnowledgeChunk.model_validate(payload))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise KnowledgeValidationError(
                f"Invalid chunk at line {line_no}: {exc}"
            ) from exc
    return chunks


def write_chunks_jsonl(chunks: Sequence[KnowledgeChunk], output_path: Path) -> None:
    """Write validated KnowledgeChunk records deterministically as UTF-8 JSONL."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(chunk.model_dump(), ensure_ascii=False, sort_keys=True)
        for chunk in chunks
    ]
    output_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def build_knowledge_base(
    sources_path: Path,
    raw_dir: Path,
    processed_dir: Path,
    target_words: int = 350,
    overlap_words: int = 50,
    max_words: int = 500,
) -> Tuple[List[KnowledgeChunk], List[str]]:
    """Extract, clean, chunk, deduplicate, and save RAG-ready chunks from local raw docs."""
    registry = load_source_registry(sources_path)
    seen_file_hashes: Dict[str, str] = {}
    seen_chunk_hashes: set[str] = set()
    all_chunks: List[KnowledgeChunk] = []
    warnings: List[str] = []
    extracted_dir = processed_dir / "extracted"

    for source in registry.sources:
        if not source.local_filename:
            continue

        file_path = raw_dir / source.local_filename
        if not file_path.is_file():
            warnings.append(
                f"Source '{source.source_id}' lists local_filename '{source.local_filename}' "
                "which is not present in raw_dir; skipped."
            )
            continue

        extracted = extract_document(file_path)
        if extracted.file_sha256 in seen_file_hashes:
            existing_id = seen_file_hashes[extracted.file_sha256]
            raise DuplicateDocumentError(
                f"Duplicate document content detected: '{source.source_id}' matches '{existing_id}'."
            )
        if source.file_sha256 and source.file_sha256.lower() != extracted.file_sha256:
            raise KnowledgeValidationError(
                f"SHA-256 mismatch for source '{source.source_id}'."
            )
        seen_file_hashes[extracted.file_sha256] = source.source_id

        if source.storage_permission != "metadata_and_citation_only":
            extracted_dir.mkdir(parents=True, exist_ok=True)
            out_txt = extracted_dir / f"{source.source_id}.txt"
            out_txt.write_text(extracted.full_text + "\n", encoding="utf-8")

        doc_chunks = chunk_document(
            extracted=extracted,
            source=source,
            target_words=target_words,
            overlap_words=overlap_words,
            max_words=max_words,
        )
        for chunk in doc_chunks:
            if chunk.content_sha256 in seen_chunk_hashes:
                warnings.append(
                    f"Skipped duplicate chunk content ({chunk.chunk_id}) from '{source.source_id}'."
                )
                continue
            seen_chunk_hashes.add(chunk.content_sha256)
            all_chunks.append(chunk)

    if all_chunks:
        write_chunks_jsonl(all_chunks, processed_dir / "chunks.jsonl")

    return all_chunks, warnings


def validate_knowledge_base(
    sources_path: Path,
    diseases_path: Path,
    chunks_path: Optional[Path] = None,
) -> Dict[str, object]:
    """Validate schema integrity, official class IDs, duplicates, and source traceability."""
    registry = load_source_registry(sources_path)
    knowledge_base = load_disease_knowledge_base(diseases_path)

    source_map = {src.source_id: src for src in registry.sources}
    errors: List[str] = []

    for record in knowledge_base.records:
        for ref in record.source_refs:
            if ref.source_id not in source_map:
                errors.append(
                    f"Disease record {record.class_index} ({record.class_name}) references "
                    f"unknown source_id '{ref.source_id}'."
                )

    chunk_count = 0
    if chunks_path is not None and chunks_path.is_file():
        chunks = load_chunks_jsonl(chunks_path)
        chunk_count = len(chunks)
        seen_chunk_ids: set[str] = set()
        seen_content_hashes: set[str] = set()
        for chunk in chunks:
            if chunk.source_id not in source_map:
                errors.append(
                    f"Chunk '{chunk.chunk_id}' references unknown source_id '{chunk.source_id}'."
                )
            if chunk.chunk_id in seen_chunk_ids:
                errors.append(f"Duplicate chunk_id detected: '{chunk.chunk_id}'.")
            seen_chunk_ids.add(chunk.chunk_id)
            if chunk.content_sha256 in seen_content_hashes:
                errors.append(
                    f"Duplicate chunk content_sha256 detected for chunk '{chunk.chunk_id}'."
                )
            seen_content_hashes.add(chunk.content_sha256)

    if errors:
        raise KnowledgeValidationError(" | ".join(errors))

    status_counts = {"draft": 0, "partially_verified": 0, "verified": 0}
    for record in knowledge_base.records:
        status_counts[record.review_status] += 1

    return {
        "source_count": len(registry.sources),
        "disease_record_count": len(knowledge_base.records),
        "chunk_count": chunk_count,
        "status_counts": status_counts,
        "records": [
            {
                "class_index": r.class_index,
                "class_name": r.class_name,
                "disease_name": r.disease_name,
                "review_status": r.review_status,
                "source_ref_count": len(r.source_refs),
            }
            for r in knowledge_base.records
        ],
    }
