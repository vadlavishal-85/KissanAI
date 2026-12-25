"""ChromaDB persistent vector-store wrapper for KisanAI agricultural evidence retrieval."""

import gc
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

import chromadb
from chromadb.errors import NotFoundError

from ..core.config import settings
from ..models.efficientnet_classifier import CLASS_NAMES
from ..schemas.knowledge import KnowledgeChunk

logger = logging.getLogger(__name__)

ScalarMetadata = Union[str, int, float, bool]
_NUM_CLASSES = len(CLASS_NAMES)


class VectorStoreError(RuntimeError):
    """Base error raised for ChromaDB vector-store failures."""


class VectorStoreCompatibilityError(VectorStoreError):
    """Raised when stored metadata or inputs violate vector-store constraints."""


@dataclass(frozen=True)
class VectorSearchHit:
    """Single nearest-neighbor hit returned from ChromaDB."""

    chunk_id: str
    text: str
    metadata: Dict[str, Any]
    distance: float


def flatten_chunk_metadata(chunk: KnowledgeChunk) -> Dict[str, ScalarMetadata]:
    """Convert a KnowledgeChunk into ChromaDB-safe scalar metadata (no lists, no None)."""
    class_set = set(chunk.class_indices)
    meta: Dict[str, ScalarMetadata] = {
        "chunk_id": chunk.chunk_id,
        "chunk_index": int(chunk.chunk_index),
        "char_count": int(chunk.char_count),
        "word_count": int(chunk.word_count),
        "content_sha256": chunk.content_sha256,
        "source_id": chunk.source_id,
        "source_title": chunk.source_title,
        "publisher": chunk.publisher,
        "source_url": chunk.source_url,
        "publication_date": chunk.publication_date or "",
        "retrieval_date": chunk.retrieval_date,
        "section_or_page": chunk.section_or_page,
        "license": chunk.license,
        "storage_permission": chunk.storage_permission,
        "class_indices": ",".join(str(idx) for idx in chunk.class_indices),
        "class_names": "|".join(chunk.class_names),
    }
    for idx in range(_NUM_CLASSES):
        meta[f"class_{idx}"] = idx in class_set
    return meta


def unflatten_chunk_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Restore list-valued class metadata and optional fields from scalar ChromaDB metadata."""
    raw_indices = str(metadata.get("class_indices", "") or "").strip()
    if raw_indices:
        class_indices = [int(tok) for tok in raw_indices.split(",") if tok.strip().isdigit()]
    else:
        class_indices = [idx for idx in range(_NUM_CLASSES) if metadata.get(f"class_{idx}") is True]

    raw_names = str(metadata.get("class_names", "") or "").strip()
    if raw_names:
        class_names = [tok for tok in raw_names.split("|") if tok]
    else:
        class_names = [CLASS_NAMES[idx] for idx in class_indices if 0 <= idx < _NUM_CLASSES]

    pub_date_raw = metadata.get("publication_date")
    publication_date = str(pub_date_raw) if pub_date_raw not in (None, "") else None

    return {
        "source_id": str(metadata.get("source_id", "")),
        "source_title": metadata.get("source_title") or None,
        "publisher": metadata.get("publisher") or None,
        "source_url": metadata.get("source_url") or None,
        "publication_date": publication_date,
        "retrieval_date": metadata.get("retrieval_date") or None,
        "section_or_page": str(metadata.get("section_or_page", "")),
        "class_indices": class_indices,
        "class_names": class_names,
    }


def _release_chroma_client(client: Any) -> None:
    """Best-effort shutdown of a ChromaDB PersistentClient to release Windows file locks.

    Compatibility note: ChromaDB 1.5.9's PersistentClient exposes no public close()
    method, and SharedSystemClient.clear_system_cache() clears the cache dict without
    stopping the underlying SQLite/HNSW system. Accessing private `_system.stop()` is
    isolated strictly in this helper so any future ChromaDB API change degrades safely.
    """
    if client is None:
        return
    try:
        system = getattr(client, "_system", None)
        stop_fn = getattr(system, "stop", None)
        if callable(stop_fn):
            stop_fn()
    except Exception:
        logger.debug("Ignoring error while stopping ChromaDB system handle.", exc_info=True)
    try:
        from chromadb.api.client import SharedSystemClient

        identifier = getattr(client, "_identifier", None)
        if identifier is not None:
            id_map = getattr(SharedSystemClient, "_identifier_to_system", None)
            ref_map = getattr(SharedSystemClient, "_identifier_to_refcount", None)
            if isinstance(id_map, dict):
                id_map.pop(identifier, None)
            if isinstance(ref_map, dict):
                ref_map.pop(identifier, None)
        else:
            SharedSystemClient.clear_system_cache()
    except Exception:
        logger.debug("Ignoring error while clearing ChromaDB client cache.", exc_info=True)
    gc.collect()


class ChromaVectorStore:
    """Thread-safe wrapper managing a single persistent ChromaDB collection."""

    def __init__(
        self,
        persist_dir: Optional[Path] = None,
        collection_name: Optional[str] = None,
        distance_metric: Optional[str] = None,
    ) -> None:
        self.persist_dir = (
            Path(persist_dir) if persist_dir is not None else settings.resolved_chroma_persist_dir()
        )
        self.collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        self.distance_metric = distance_metric or settings.CHROMA_DISTANCE_METRIC
        self._client = None
        self._lock = threading.RLock()

    def _get_client(self):
        with self._lock:
            if self._client is None:
                self.persist_dir.mkdir(parents=True, exist_ok=True)
                self._client = chromadb.PersistentClient(path=str(self.persist_dir))
            return self._client

    def _get_existing_collection(self):
        """Return the collection if persistent storage and collection both exist, else None."""
        if not self.persist_dir.is_dir():
            return None
        client = self._get_client()
        try:
            return client.get_collection(name=self.collection_name)
        except (NotFoundError, ValueError):
            return None

    def ensure_collection(self):
        """Get or create the configured ChromaDB collection with cosine distance."""
        with self._lock:
            client = self._get_client()
            return client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": self.distance_metric},
            )

    def count(self) -> int:
        """Return the number of stored chunks, or 0 if index/collection does not exist."""
        with self._lock:
            collection = self._get_existing_collection()
            if collection is None:
                return 0
            return int(collection.count())

    def inspect_collection(self) -> Dict[str, Any]:
        """Return lightweight metadata describing the current index state."""
        with self._lock:
            collection = self._get_existing_collection()
            if collection is None:
                return {
                    "exists": False,
                    "collection_name": self.collection_name,
                    "distance_metric": self.distance_metric,
                    "count": 0,
                    "metadata": {},
                }
            return {
                "exists": True,
                "collection_name": self.collection_name,
                "distance_metric": self.distance_metric,
                "count": int(collection.count()),
                "metadata": dict(collection.metadata or {}),
            }

    def reset_collection(self) -> None:
        """Explicit administrative reset: delete and recreate the collection cleanly."""
        with self._lock:
            client = self._get_client()
            try:
                client.delete_collection(name=self.collection_name)
            except (NotFoundError, ValueError):
                pass
            client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": self.distance_metric},
            )

    def upsert_chunks(
        self,
        chunks: Sequence[KnowledgeChunk],
        embeddings: Sequence[Sequence[float]],
        batch_size: int = 32,
    ) -> int:
        """Idempotently upsert chunks keyed by deterministic chunk_id."""
        if len(chunks) != len(embeddings):
            raise VectorStoreCompatibilityError(
                "chunks and embeddings must have identical lengths."
            )
        if not chunks:
            return 0
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1.")

        seen_ids: set[str] = set()
        for chunk in chunks:
            if chunk.chunk_id in seen_ids:
                raise VectorStoreCompatibilityError(
                    f"Duplicate chunk_id in batch: '{chunk.chunk_id}'."
                )
            seen_ids.add(chunk.chunk_id)

        with self._lock:
            collection = self.ensure_collection()
            for start in range(0, len(chunks), batch_size):
                batch_chunks = chunks[start : start + batch_size]
                batch_embs = [list(map(float, emb)) for emb in embeddings[start : start + batch_size]]
                ids = [c.chunk_id for c in batch_chunks]
                documents = [c.text for c in batch_chunks]
                metadatas = [flatten_chunk_metadata(c) for c in batch_chunks]
                collection.upsert(
                    ids=ids,
                    documents=documents,
                    embeddings=batch_embs,
                    metadatas=metadatas,
                )
        return len(chunks)

    def query(
        self,
        query_embedding: Sequence[float],
        top_k: int = 5,
        class_index: Optional[int] = None,
    ) -> List[VectorSearchHit]:
        """Run nearest-neighbor cosine search with optional official class_index filtering."""
        if top_k < 1:
            raise ValueError("top_k must be >= 1.")
        if class_index is not None and not 0 <= class_index < _NUM_CLASSES:
            raise VectorStoreCompatibilityError(
                f"class_index must be between 0 and {_NUM_CLASSES - 1}, got {class_index}."
            )

        with self._lock:
            collection = self._get_existing_collection()
            if collection is None:
                return []
            total = int(collection.count())
            if total == 0:
                return []

            n_results = min(top_k, total)
            where_filter = {f"class_{class_index}": True} if class_index is not None else None
            raw = collection.query(
                query_embeddings=[list(map(float, query_embedding))],
                n_results=n_results,
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )

        ids = (raw.get("ids") or [[]])[0]
        documents = (raw.get("documents") or [[]])[0]
        metadatas = (raw.get("metadatas") or [[]])[0]
        distances = (raw.get("distances") or [[]])[0]

        hits: List[VectorSearchHit] = []
        for chunk_id, doc_text, meta, dist in zip(ids, documents, metadatas, distances):
            hits.append(
                VectorSearchHit(
                    chunk_id=str(chunk_id),
                    text=str(doc_text or ""),
                    metadata=dict(meta or {}),
                    distance=float(dist),
                )
            )
        return hits

    def close(self) -> None:
        """Release cached ChromaDB client handles cleanly."""
        with self._lock:
            client = self._client
            self._client = None
        _release_chroma_client(client)


_store_lock = threading.Lock()
_store_instance: Optional[ChromaVectorStore] = None


def get_vector_store() -> ChromaVectorStore:
    """Return the lazily initialized singleton ChromaVectorStore."""
    global _store_instance
    if _store_instance is None:
        with _store_lock:
            if _store_instance is None:
                _store_instance = ChromaVectorStore()
    return _store_instance


def set_vector_store(store: Optional[ChromaVectorStore]) -> None:
    """Override the singleton ChromaVectorStore (intended for testing/injection)."""
    global _store_instance
    with _store_lock:
        _store_instance = store


def reset_vector_store() -> None:
    """Close and clear the cached singleton ChromaVectorStore."""
    global _store_instance
    with _store_lock:
        old = _store_instance
        _store_instance = None
    if old is not None:
        old.close()
