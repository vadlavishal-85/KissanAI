"""Local multilingual embedding service (intfloat/multilingual-e5-small) for KisanAI."""

import logging
import math
import threading
from pathlib import Path
from typing import Callable, List, Optional, Sequence

import torch

from ..core.config import settings

logger = logging.getLogger(__name__)

DOCUMENT_PREFIX = "passage: "
QUERY_PREFIX = "query: "

EncoderCallable = Callable[[List[str]], Sequence[Sequence[float]]]


class EmbeddingServiceError(RuntimeError):
    """Base error raised for embedding service failures."""


class EmbeddingModelNotFoundError(EmbeddingServiceError):
    """Raised when the configured local embedding model directory is missing or empty."""


class EmbeddingDimensionError(EmbeddingServiceError):
    """Raised when generated embeddings fail dimension or numeric validity checks."""


def _resolve_embedding_device(requested_device: str = "auto") -> str:
    choice = (requested_device or "auto").strip().lower()
    if choice == "cpu":
        return "cpu"
    if choice == "cuda":
        if torch.cuda.is_available():
            return "cuda"
        logger.warning(
            "EMBEDDING_DEVICE='cuda' requested, but CUDA is unavailable. Falling back to CPU."
        )
        return "cpu"
    if choice == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    logger.warning("Unrecognized EMBEDDING_DEVICE='%s'; using automatic selection.", choice)
    return "cuda" if torch.cuda.is_available() else "cpu"


def _normalize_and_validate(
    vectors: Sequence[Sequence[float]], expected_dim: int
) -> List[List[float]]:
    """Validate shape/finiteness and L2-normalize vectors for cosine retrieval."""
    normalized: List[List[float]] = []
    for row in vectors:
        values = [float(v) for v in row]
        if len(values) != expected_dim:
            raise EmbeddingDimensionError(
                f"Invalid embedding dimension: expected {expected_dim}, got {len(values)}."
            )
        if not all(math.isfinite(v) for v in values):
            raise EmbeddingDimensionError("Embedding vector contains NaN or infinite values.")
        norm = math.sqrt(sum(v * v for v in values))
        if norm == 0.0:
            raise EmbeddingDimensionError("Embedding vector has zero magnitude.")
        normalized.append([v / norm for v in values])
    return normalized


class EmbeddingService:
    """Thread-safe lazy loader for local E5 multilingual embeddings (no auto-download)."""

    def __init__(
        self,
        model_dir: Optional[Path] = None,
        model_name: Optional[str] = None,
        dimension: Optional[int] = None,
        device: Optional[str] = None,
        encoder: Optional[EncoderCallable] = None,
    ) -> None:
        self.model_dir = (
            Path(model_dir) if model_dir is not None else settings.resolved_embedding_model_dir()
        )
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self.dimension = dimension if dimension is not None else settings.EMBEDDING_DIMENSION
        self.device = _resolve_embedding_device(
            device if device is not None else settings.EMBEDDING_DEVICE
        )
        self._injected_encoder = encoder
        self._model = None
        self._load_lock = threading.Lock()
        self._encode_lock = threading.Lock()

    def _ensure_local_model_present(self) -> None:
        if not self.model_dir.is_dir() or not any(self.model_dir.iterdir()):
            logger.error("Local embedding model directory missing or empty: %s", self.model_dir)
            raise EmbeddingModelNotFoundError(
                "Local embedding model weights are not installed. "
                f"Download '{self.model_name}' into the configured local model directory "
                "during the model-setup step before building the index or querying."
            )

    def _get_loaded_model(self):
        if self._model is None:
            with self._load_lock:
                if self._model is None:
                    self._ensure_local_model_present()
                    try:
                        from sentence_transformers import SentenceTransformer

                        self._model = SentenceTransformer(
                            str(self.model_dir),
                            device=self.device,
                            local_files_only=True,
                        )
                    except Exception as exc:
                        logger.exception(
                            "Failed loading local embedding model from %s", self.model_dir
                        )
                        raise EmbeddingServiceError(
                            "Failed to load the local embedding model."
                        ) from exc
                    logger.info(
                        "Loaded embedding model '%s' on device=%s from local directory.",
                        self.model_name,
                        self.device,
                    )
        return self._model

    def _encode_raw(self, prefixed_texts: List[str], batch_size: int = 32) -> List[List[float]]:
        if not prefixed_texts:
            return []

        if self._injected_encoder is not None:
            raw_vectors = self._injected_encoder(prefixed_texts)
            if len(raw_vectors) != len(prefixed_texts):
                raise EmbeddingDimensionError(
                    "Encoder returned an unexpected number of embedding vectors."
                )
            return _normalize_and_validate(raw_vectors, expected_dim=self.dimension)

        model = self._get_loaded_model()
        with self._encode_lock:
            encoded = model.encode(
                prefixed_texts,
                batch_size=batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        raw_list = encoded.tolist()
        if len(raw_list) != len(prefixed_texts):
            raise EmbeddingDimensionError(
                "Embedding model returned an unexpected number of embedding vectors."
            )
        return _normalize_and_validate(raw_list, expected_dim=self.dimension)

    def embed_documents(self, texts: Sequence[str], batch_size: int = 32) -> List[List[float]]:
        """Embed knowledge-base document chunks using the required E5 'passage: ' prefix."""
        if not texts:
            return []
        prefixed = [f"{DOCUMENT_PREFIX}{t.strip()}" for t in texts]
        return self._encode_raw(prefixed, batch_size=batch_size)

    def embed_query(self, query: str) -> List[float]:
        """Embed a single search query using the required E5 'query: ' prefix."""
        cleaned = (query or "").strip()
        if not cleaned:
            raise ValueError("query must not be empty.")
        return self._encode_raw([f"{QUERY_PREFIX}{cleaned}"], batch_size=1)[0]


_service_lock = threading.Lock()
_service_instance: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    """Return the lazily initialized singleton EmbeddingService."""
    global _service_instance
    if _service_instance is None:
        with _service_lock:
            if _service_instance is None:
                _service_instance = EmbeddingService()
    return _service_instance


def set_embedding_service(service: Optional[EmbeddingService]) -> None:
    """Override the singleton EmbeddingService (intended for testing/injection)."""
    global _service_instance
    with _service_lock:
        _service_instance = service


def reset_embedding_service() -> None:
    """Clear the cached singleton EmbeddingService."""
    set_embedding_service(None)
