"""Application configuration powered by Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
ENV_FILE = BACKEND_DIR / ".env"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "kisanai_efficientnet_b0_experiment_c.pth"
DEFAULT_EMBEDDING_MODEL_DIR = (
    PROJECT_ROOT / "models" / "embeddings" / "multilingual-e5-small"
)
DEFAULT_CHROMA_PERSIST_DIR = PROJECT_ROOT / "chroma_db"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = Field(default="KisanAI", description="Application display name.")
    APP_VERSION: str = Field(default="1.0.0", description="Semantic API version.")
    APP_ENV: str = Field(
        default="development",
        description="Runtime environment (development, staging, production).",
    )
    DEBUG: bool = Field(default=True, description="Enable debug mode.")
    API_PREFIX: str = Field(default="/api", description="Base prefix for API routes.")

    # Placeholder only for future LLM integration phases (never commit real secrets).
    GEMINI_API_KEY: str = Field(
        default="",
        description="Placeholder API key for future Gemini API integration.",
    )

    # Allowed origins for future React + Vite frontend integration.
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        description="Origins permitted by CORS middleware.",
    )

    # EfficientNet-B0 Experiment C inference configuration.
    MODEL_PATH: Path = Field(
        default=DEFAULT_MODEL_PATH,
        description="Filesystem path to the trained EfficientNet-B0 checkpoint.",
    )
    MODEL_ARCHITECTURE: str = Field(
        default="EfficientNet-B0",
        description="Human-readable model architecture label.",
    )
    MODEL_EXPERIMENT: str = Field(
        default="Experiment C",
        description="Training experiment identifier for the loaded checkpoint.",
    )
    MODEL_IMAGE_SIZE: int = Field(
        default=224,
        ge=1,
        description="Square input image resolution expected by the model.",
    )
    MODEL_NUM_CLASSES: int = Field(
        default=10,
        ge=1,
        description="Expected number of output disease classes.",
    )
    MODEL_DEVICE: str = Field(
        default="auto",
        description="Inference device selection: 'auto', 'cuda', or 'cpu'.",
    )
    TOP_K_PREDICTIONS: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Number of top class predictions to include in responses.",
    )
    MAX_UPLOAD_SIZE_MB: int = Field(
        default=10,
        ge=1,
        description="Maximum accepted image upload size in megabytes.",
    )
    MIN_IMAGE_DIMENSION: int = Field(
        default=16,
        ge=1,
        description="Minimum accepted image width and height in pixels.",
    )
    MAX_IMAGE_DIMENSION: int = Field(
        default=8192,
        ge=16,
        description="Maximum accepted image width and height in pixels.",
    )
    ALLOWED_IMAGE_CONTENT_TYPES: List[str] = Field(
        default_factory=lambda: [
            "image/jpeg",
            "image/jpg",
            "image/png",
            "image/webp",
            "image/bmp",
        ],
        description="Permitted MIME content types for leaf image uploads.",
    )
    ALLOWED_IMAGE_EXTENSIONS: List[str] = Field(
        default_factory=lambda: [".jpg", ".jpeg", ".png", ".webp", ".bmp"],
        description="Permitted filename extensions for leaf image uploads.",
    )
    ALLOWED_IMAGE_FORMATS: List[str] = Field(
        default_factory=lambda: ["JPEG", "PNG", "WEBP", "BMP"],
        description="Permitted decoded Pillow image formats.",
    )

    @property
    def max_upload_size_bytes(self) -> int:
        """Return the maximum upload size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def resolved_model_path(self) -> Path:
        """Resolve MODEL_PATH relative to the project root when not absolute."""
        if self.MODEL_PATH.is_absolute():
            return self.MODEL_PATH
        return (PROJECT_ROOT / self.MODEL_PATH).resolve()

    # Phase 3 RAG retrieval: multilingual embeddings & ChromaDB configuration.
    EMBEDDING_MODEL_NAME: str = Field(
        default="intfloat/multilingual-e5-small",
        description="Identifier of the multilingual embedding model.",
    )
    EMBEDDING_MODEL_DIR: Path = Field(
        default=DEFAULT_EMBEDDING_MODEL_DIR,
        description="Local directory containing downloaded embedding model weights.",
    )
    EMBEDDING_DIMENSION: int = Field(
        default=384,
        ge=1,
        description="Expected output embedding vector dimension.",
    )
    EMBEDDING_DEVICE: str = Field(
        default="auto",
        description="Embedding device selection: 'auto', 'cuda', or 'cpu'.",
    )
    CHROMA_PERSIST_DIR: Path = Field(
        default=DEFAULT_CHROMA_PERSIST_DIR,
        description="Persistent local directory for ChromaDB storage (git-ignored).",
    )
    CHROMA_COLLECTION_NAME: str = Field(
        default="kisanai_tomato_kb_curated_v1",
        min_length=3,
        description="ChromaDB collection storing tomato agricultural knowledge chunks.",
    )
    CHROMA_DISTANCE_METRIC: str = Field(
        default="cosine",
        description="ChromaDB HNSW vector distance metric.",
    )
    RETRIEVAL_TOP_K: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Default number of knowledge chunks returned per query.",
    )
    RETRIEVAL_MAX_TOP_K: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Maximum permitted top_k value for retrieval requests.",
    )
    RETRIEVAL_MIN_SIMILARITY: float = Field(
        default=0.35,
        ge=-1.0,
        le=1.0,
        description="Minimum cosine similarity score required to keep retrieved evidence.",
    )

    def resolved_embedding_model_dir(self) -> Path:
        """Resolve EMBEDDING_MODEL_DIR relative to the project root when not absolute."""
        if self.EMBEDDING_MODEL_DIR.is_absolute():
            return self.EMBEDDING_MODEL_DIR
        return (PROJECT_ROOT / self.EMBEDDING_MODEL_DIR).resolve()

    def resolved_chroma_persist_dir(self) -> Path:
        """Resolve CHROMA_PERSIST_DIR relative to the project root when not absolute."""
        if self.CHROMA_PERSIST_DIR.is_absolute():
            return self.CHROMA_PERSIST_DIR
        return (PROJECT_ROOT / self.CHROMA_PERSIST_DIR).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
