"""Pydantic schemas for KisanAI's evidence-grounded agricultural knowledge base."""

import hashlib
import re
from datetime import date
from pathlib import PurePosixPath, PureWindowsPath
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..models.efficientnet_classifier import CLASS_NAMES, READABLE_DISEASE_NAMES

SourceType = Literal[
    "icar", "university", "govt_india", "fao", "cabi", "extension", "other"
]
RegionRelevance = Literal["india", "south_india", "global"]
StoragePermission = Literal[
    "redistributable", "local_only_no_git", "metadata_and_citation_only"
]
ReliabilityTier = Literal["high", "medium"]
DiseaseCategory = Literal[
    "bacterial", "fungal", "oomycete", "pest", "viral", "healthy"
]
RecordReviewStatus = Literal["draft", "partially_verified", "verified"]

_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_NUM_CLASSES = len(CLASS_NAMES)


def _validate_iso_date(value: Optional[str], field_name: str) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank when provided.")
    date.fromisoformat(cleaned)
    return cleaned


def _validate_sha256(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    lowered = value.strip().lower()
    if not _SHA256_PATTERN.match(lowered):
        raise ValueError("file_sha256 / content_sha256 must be a 64-character hex string.")
    return lowered


def _validate_class_index(idx: int) -> int:
    if not 0 <= idx < _NUM_CLASSES:
        raise ValueError(f"class_index must be between 0 and {_NUM_CLASSES - 1}, got {idx}.")
    return idx


class SourceRecord(BaseModel):
    """Metadata and reuse governance record for a single agricultural source."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(..., description="Unique lowercase slug identifier.")
    title: str = Field(..., min_length=3, description="Exact title of the source or portal.")
    publisher: str = Field(..., min_length=2, description="Issuing institution or publisher.")
    author: Optional[str] = Field(default=None, description="Author(s), when stated.")
    source_type: SourceType
    region_relevance: RegionRelevance
    url: str = Field(..., description="Canonical HTTP(S) URL of the source.")
    local_filename: Optional[str] = Field(
        default=None,
        description="Optional relative filename inside data/documents/raw/.",
    )
    file_sha256: Optional[str] = Field(
        default=None,
        description="SHA-256 hex digest of the local raw file when stored.",
    )
    publication_date: Optional[str] = Field(
        default=None,
        description="Publication date (ISO YYYY-MM-DD or year string) when verified.",
    )
    retrieval_date: str = Field(..., description="ISO date (YYYY-MM-DD) when retrieved/checked.")
    license: str = Field(..., min_length=3, description="License or reuse terms, or explicit unverified note.")
    storage_permission: StoragePermission
    covered_class_indices: List[int] = Field(
        ..., min_length=1, description="Official class indices (0-9) covered by this source."
    )
    reliability_tier: ReliabilityTier
    reliability_notes: str = Field(..., min_length=5)

    @field_validator("source_id")
    @classmethod
    def check_source_id(cls, value: str) -> str:
        if not _SLUG_PATTERN.match(value):
            raise ValueError(
                "source_id must contain only lowercase letters, digits, '_' or '-'."
            )
        return value

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        if not (value.startswith("https://") or value.startswith("http://")):
            raise ValueError("url must start with https:// or http://.")
        return value

    @field_validator("local_filename")
    @classmethod
    def check_local_filename(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if (
            PurePosixPath(value).is_absolute()
            or PureWindowsPath(value).is_absolute()
            or ".." in PurePosixPath(value).parts
            or ".." in PureWindowsPath(value).parts
        ):
            raise ValueError("local_filename must be a safe relative path without '..'.")
        return value

    @field_validator("file_sha256")
    @classmethod
    def check_sha256(cls, value: Optional[str]) -> Optional[str]:
        return _validate_sha256(value)

    @field_validator("retrieval_date")
    @classmethod
    def check_retrieval_date(cls, value: str) -> str:
        validated = _validate_iso_date(value, "retrieval_date")
        assert validated is not None
        return validated

    @field_validator("covered_class_indices")
    @classmethod
    def check_covered_classes(cls, values: List[int]) -> List[int]:
        for idx in values:
            _validate_class_index(idx)
        if len(values) != len(set(values)):
            raise ValueError("covered_class_indices must not contain duplicates.")
        return values


class SourceRegistry(BaseModel):
    """Collection of registered agricultural sources with uniqueness guarantees."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0.0"
    sources: List[SourceRecord] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_uniqueness(self) -> "SourceRegistry":
        seen_ids: set[str] = set()
        seen_hashes: set[str] = set()
        for src in self.sources:
            if src.source_id in seen_ids:
                raise ValueError(f"Duplicate source_id detected: {src.source_id}")
            seen_ids.add(src.source_id)
            if src.file_sha256:
                if src.file_sha256 in seen_hashes:
                    raise ValueError(
                        f"Duplicate file_sha256 detected for source '{src.source_id}'."
                    )
                seen_hashes.add(src.file_sha256)
        return self


class SourceReference(BaseModel):
    """Inline provenance citation linking a disease record to a registered source."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(..., min_length=1)
    section_or_page: str = Field(..., min_length=1)
    publication_date: Optional[str] = None
    retrieval_date: Optional[str] = None

    @field_validator("retrieval_date")
    @classmethod
    def check_retrieval_date(cls, value: Optional[str]) -> Optional[str]:
        return _validate_iso_date(value, "retrieval_date")


class SimilarDiseaseComparison(BaseModel):
    """Distinguishing comparison against another official KisanAI tomato class."""

    model_config = ConfigDict(extra="forbid")

    class_name: str
    distinguishing_symptoms: str = Field(..., min_length=5)

    @field_validator("class_name")
    @classmethod
    def check_official_class_name(cls, value: str) -> str:
        if value not in CLASS_NAMES:
            raise ValueError(f"Unknown class_name '{value}'; must match official CLASS_NAMES.")
        return value


class DiseaseKnowledgeRecord(BaseModel):
    """Structured evidence-grounded record for one official tomato class (0-9)."""

    model_config = ConfigDict(extra="forbid")

    class_index: int
    class_name: str
    disease_name: str
    category: DiseaseCategory
    causal_agent: Optional[str] = None
    short_description: str = ""
    visible_symptoms: List[str] = Field(default_factory=list)
    causes_and_contributing_conditions: List[str] = Field(default_factory=list)
    environmental_factors: List[str] = Field(default_factory=list)
    similar_diseases: List[SimilarDiseaseComparison] = Field(default_factory=list)
    prevention_and_cultural_management: List[str] = Field(default_factory=list)
    safe_immediate_actions: List[str] = Field(default_factory=list)
    when_to_consult_expert: List[str] = Field(default_factory=list)
    source_refs: List[SourceReference] = Field(default_factory=list)
    review_status: RecordReviewStatus = "draft"
    evidence_notes: str = Field(..., min_length=5)
    disclaimer: str = Field(..., min_length=10)

    @model_validator(mode="after")
    def check_official_identity_and_status(self) -> "DiseaseKnowledgeRecord":
        _validate_class_index(self.class_index)
        expected_class_name = CLASS_NAMES[self.class_index]
        if self.class_name != expected_class_name:
            raise ValueError(
                f"class_name '{self.class_name}' does not match official "
                f"CLASS_NAMES[{self.class_index}]='{expected_class_name}'."
            )
        expected_readable = READABLE_DISEASE_NAMES[expected_class_name]
        if self.disease_name != expected_readable:
            raise ValueError(
                f"disease_name '{self.disease_name}' does not match official "
                f"READABLE_DISEASE_NAMES['{expected_class_name}']='{expected_readable}'."
            )
        if self.review_status in ("partially_verified", "verified") and not self.source_refs:
            raise ValueError(
                f"Record {self.class_index} ({self.class_name}) marked '{self.review_status}' "
                "must include at least one source_ref."
            )
        if self.review_status == "verified":
            if not self.short_description.strip() or not self.visible_symptoms:
                raise ValueError(
                    f"Verified record {self.class_index} must include short_description "
                    "and visible_symptoms."
                )
            if not self.prevention_and_cultural_management or not self.when_to_consult_expert:
                raise ValueError(
                    f"Verified record {self.class_index} must include prevention_and_cultural_management "
                    "and when_to_consult_expert."
                )
        return self


class DiseaseKnowledgeBase(BaseModel):
    """Complete structured knowledge base covering all 10 official tomato classes."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0.0"
    records: List[DiseaseKnowledgeRecord]

    @model_validator(mode="after")
    def check_exact_ten_classes(self) -> "DiseaseKnowledgeBase":
        indices = [r.class_index for r in self.records]
        if len(indices) != _NUM_CLASSES or set(indices) != set(range(_NUM_CLASSES)):
            raise ValueError(
                f"DiseaseKnowledgeBase must contain exactly {_NUM_CLASSES} unique records "
                f"for class indices 0-{_NUM_CLASSES - 1}."
            )
        if indices != list(range(_NUM_CLASSES)):
            raise ValueError("DiseaseKnowledgeBase records must be ordered by class_index 0..9.")
        return self


class KnowledgeChunk(BaseModel):
    """Traceable, RAG-ready document chunk prepared for future embeddings & ChromaDB."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: str = Field(..., min_length=8)
    source_id: str = Field(..., min_length=1)
    source_title: str = Field(..., min_length=1)
    publisher: str = Field(..., min_length=1)
    source_url: str = Field(..., min_length=1)
    publication_date: Optional[str] = None
    retrieval_date: str
    license: str = Field(..., min_length=1)
    storage_permission: StoragePermission
    class_indices: List[int] = Field(..., min_length=1)
    class_names: List[str] = Field(..., min_length=1)
    section_or_page: str = Field(..., min_length=1)
    chunk_index: int = Field(..., ge=0)
    text: str = Field(..., min_length=1)
    char_count: int = Field(..., ge=1)
    word_count: int = Field(..., ge=1)
    content_sha256: str

    @field_validator("retrieval_date")
    @classmethod
    def check_retrieval_date(cls, value: str) -> str:
        validated = _validate_iso_date(value, "retrieval_date")
        assert validated is not None
        return validated

    @field_validator("content_sha256")
    @classmethod
    def check_content_hash(cls, value: str) -> str:
        validated = _validate_sha256(value)
        assert validated is not None
        return validated

    @model_validator(mode="after")
    def check_chunk_consistency(self) -> "KnowledgeChunk":
        for idx in self.class_indices:
            _validate_class_index(idx)
        if len(self.class_indices) != len(set(self.class_indices)):
            raise ValueError("Chunk class_indices must not contain duplicates.")
        expected_names = [CLASS_NAMES[i] for i in self.class_indices]
        if self.class_names != expected_names:
            raise ValueError("Chunk class_names must exactly match official CLASS_NAMES for class_indices.")
        if "\x00" in self.text or not self.text.strip():
            raise ValueError("Chunk text must be non-empty and contain no null bytes.")
        if self.char_count != len(self.text):
            raise ValueError("Chunk char_count does not match len(text).")
        if self.word_count != len(self.text.split()):
            raise ValueError("Chunk word_count does not match len(text.split()).")
        computed = hashlib.sha256(self.text.encode("utf-8")).hexdigest()
        if self.content_sha256 != computed:
            raise ValueError("Chunk content_sha256 does not match SHA-256 of chunk text.")
        return self
