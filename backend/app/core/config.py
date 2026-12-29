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
DEFAULT_DOMAIN_MODEL_PATH = PROJECT_ROOT / "models" / "kisanai_tomato_domain_classifier.pth"
DEFAULT_EMBEDDING_MODEL_DIR = (
    PROJECT_ROOT / "models" / "embeddings" / "multilingual-e5-small"
)
DEFAULT_CHROMA_PERSIST_DIR = PROJECT_ROOT / "chroma_db"
DEFAULT_CONVERSATION_DB_PATH = (
    PROJECT_ROOT / "data" / "conversations" / "kisanai_conversations.sqlite3"
)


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

    # Phase 5 Step 2: Provider-independent LLM advisory settings (DISABLED by default).
    # Keep real credentials strictly in git-ignored backend/.env or environment variables.
    LLM_PROVIDER: str = Field(
        default="disabled",
        description="Active LLM provider: 'disabled', 'gemini', or 'groq'.",
    )
    LLM_MODEL: str = Field(
        default="gemini-3.5-flash-lite",
        description="Model identifier for the primary LLM provider.",
    )
    LLM_API_KEY: str = Field(
        default="",
        description="Optional generic API key override (falls back to provider-specific key).",
    )
    LLM_TIMEOUT_SECONDS: float = Field(
        default=20.0,
        ge=1.0,
        le=120.0,
        description="HTTP timeout in seconds for external LLM provider requests.",
    )
    LLM_FALLBACK_ENABLED: bool = Field(
        default=False,
        description="Explicitly allow falling back to LLM_FALLBACK_PROVIDER on primary failure.",
    )
    LLM_FALLBACK_PROVIDER: str = Field(
        default="groq",
        description="Optional fallback provider identifier ('groq' or 'gemini').",
    )
    GROQ_API_KEY: str = Field(
        default="",
        description="Optional API key for Groq fallback/primary provider.",
    )
    GROQ_MODEL: str = Field(
        default="llama-3.3-70b-versatile",
        description="Model identifier for Groq OpenAI-compatible chat completions.",
    )

    # Sarvam AI Translation API settings (backend-only; NEVER expose key to frontend).
    SARVAM_API_KEY: str = Field(
        default="",
        description="API subscription key for Sarvam AI translation (stored strictly in backend/.env).",
    )
    SARVAM_TRANSLATE_URL: str = Field(
        default="https://api.sarvam.ai/translate",
        description="Official Sarvam AI REST translation endpoint.",
    )
    SARVAM_TRANSLATE_MODEL: str = Field(
        default="mayura:v1",
        description="Sarvam translation model ('mayura:v1' or 'sarvam-translate:v1').",
    )
    SARVAM_TRANSLATE_TIMEOUT_SECONDS: float = Field(
        default=20.0,
        ge=1.0,
        le=60.0,
        description="HTTP timeout in seconds for Sarvam AI translation requests.",
    )
    SARVAM_CACHE_MAX_ITEMS: int = Field(
        default=2000,
        ge=0,
        description="Maximum number of cached translation entries held in memory.",
    )
    SARVAM_CACHE_TTL_SECONDS: int = Field(
        default=86400,
        ge=0,
        description="TTL in seconds for cached Sarvam translation results.",
    )
    SARVAM_STT_URL: str = Field(
        default="https://api.sarvam.ai/speech-to-text",
        description="Official Sarvam AI Speech-to-Text REST endpoint.",
    )
    SARVAM_STT_MODEL: str = Field(
        default="saaras:v4",
        description="Sarvam AI Speech-to-Text model identifier.",
    )
    SARVAM_TTS_URL: str = Field(
        default="https://api.sarvam.ai/text-to-speech",
        description="Official Sarvam AI Text-to-Speech REST endpoint.",
    )
    SARVAM_TTS_MODEL: str = Field(
        default="bulbul:v3",
        description="Sarvam AI Text-to-Speech model identifier.",
    )
    SARVAM_TTS_SPEAKER: str = Field(
        default="shubh",
        description="Default Sarvam Bulbul v3 speaker voice for KisanAI Farmer Assistant.",
    )
    SARVAM_VOICE_TIMEOUT_SECONDS: float = Field(
        default=30.0,
        ge=5.0,
        le=90.0,
        description="HTTP timeout in seconds for Sarvam STT/TTS API requests.",
    )
    SARVAM_MAX_AUDIO_BYTES: int = Field(
        default=10 * 1024 * 1024,
        ge=1024,
        description="Maximum accepted uploaded audio size in bytes for STT.",
    )

    # Persistent SQLite conversation history (separate from ChromaDB agricultural KB).
    CONVERSATION_DB_PATH: Path = Field(
        default=DEFAULT_CONVERSATION_DB_PATH,
        description="SQLite database file for persistent Ask AI conversation history.",
    )
    CONVERSATION_RECENT_WINDOW: int = Field(
        default=8,
        ge=2,
        le=30,
        description="Number of recent messages passed verbatim to Gemini as context.",
    )

    # Government Open Data Platform (data.gov.in) mandi price API (backend-only; NO secrets in frontend).
    DATA_GOV_API_KEY: str = Field(
        default="",
        description="Free personal API key from https://data.gov.in for live mandi prices.",
    )
    DATA_GOV_IN_API_KEY: str = Field(
        default="",
        description="Optional alias for DATA_GOV_API_KEY.",
    )
    DATA_GOV_IN_MANDI_RESOURCE_ID: str = Field(
        default="9ef84268-d588-465a-a308-a864a43d0070",
        description="Official AGMARKNET Current Daily Price resource ID on data.gov.in.",
    )
    DATA_GOV_IN_BASE_URL: str = Field(
        default="https://api.data.gov.in/resource",
        description="Base URL for data.gov.in resource API.",
    )
    MARKET_PRICES_TIMEOUT_SECONDS: float = Field(
        default=25.0,
        ge=1.0,
        le=60.0,
        description="HTTP timeout in seconds for data.gov.in mandi API calls.",
    )
    MARKET_PRICES_CACHE_TTL_SECONDS: int = Field(
        default=900,
        ge=0,
        description="In-memory TTL cache duration in seconds for mandi price responses.",
    )

    # Allowed origins for future React + Vite frontend integration.
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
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

    # Phase 4.5 Step 2: Provisional image-quality validation thresholds (synthetic-calibrated).
    # NOTE: Not yet calibrated on a real-world tomato field-photo dataset.
    IMAGE_QUALITY_VALIDATION_ENABLED: bool = Field(
        default=True,
        description="Enable pre-inference image-quality checks (blank, exposure, blur).",
    )
    QUALITY_MAX_WORKING_DIMENSION: int = Field(
        default=512,
        ge=64,
        description="Max side length used when normalizing resolution for Laplacian blur checks.",
    )
    QUALITY_MIN_BRIGHTNESS_STD: float = Field(
        default=8.0,
        ge=0.0,
        description="Minimum grayscale standard deviation required (provisional uniformity gate).",
    )
    QUALITY_MIN_RGB_CHANNEL_STD: float = Field(
        default=10.0,
        ge=0.0,
        description="Minimum max-channel RGB standard deviation required (provisional uniformity gate).",
    )
    QUALITY_MIN_MEAN_BRIGHTNESS: float = Field(
        default=25.0,
        ge=0.0,
        le=255.0,
        description="Minimum acceptable mean grayscale brightness (0-255, provisional).",
    )
    QUALITY_MAX_MEAN_BRIGHTNESS: float = Field(
        default=235.0,
        ge=0.0,
        le=255.0,
        description="Maximum acceptable mean grayscale brightness (0-255, provisional).",
    )
    QUALITY_DARK_PIXEL_THRESHOLD: int = Field(
        default=20,
        ge=0,
        le=255,
        description="Pixel intensity cutoff for counting severely underexposed pixels.",
    )
    QUALITY_MAX_DARK_PIXEL_FRACTION: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Max allowed fraction of severely dark pixels when mean brightness is also low.",
    )
    QUALITY_DARK_FALLBACK_MEAN_BRIGHTNESS: float = Field(
        default=45.0,
        ge=0.0,
        le=255.0,
        description="Mean brightness ceiling paired with QUALITY_MAX_DARK_PIXEL_FRACTION.",
    )
    QUALITY_BRIGHT_PIXEL_THRESHOLD: int = Field(
        default=245,
        ge=0,
        le=255,
        description="Pixel intensity cutoff for counting severely overexposed/clipped pixels.",
    )
    QUALITY_MAX_BRIGHT_PIXEL_FRACTION: float = Field(
        default=0.70,
        ge=0.0,
        le=1.0,
        description="Max allowed fraction of clipped bright pixels when mean brightness is also high.",
    )
    QUALITY_BRIGHT_FALLBACK_MEAN_BRIGHTNESS: float = Field(
        default=215.0,
        ge=0.0,
        le=255.0,
        description="Mean brightness floor paired with QUALITY_MAX_BRIGHT_PIXEL_FRACTION.",
    )
    QUALITY_MIN_LAPLACIAN_VARIANCE: float = Field(
        default=5.0,
        ge=0.0,
        description="Minimum Laplacian variance for sharpness/detail check (provisional, conservative).",
    )

    # Phase 4.5 Step 3: Tomato-leaf vs non-tomato domain gate (DISABLED BY DEFAULT).
    # No positive/negative training dataset exists locally yet; do NOT enable until a
    # validated checkpoint passes held-out evaluation and sets validated_for_production=True.
    IMAGE_DOMAIN_VALIDATION_ENABLED: bool = Field(
        default=False,
        description="Enable pre-disease tomato-leaf domain gate (requires validated checkpoint).",
    )
    DOMAIN_MODEL_PATH: Path = Field(
        default=DEFAULT_DOMAIN_MODEL_PATH,
        description="Filesystem path to the optional binary tomato-leaf domain checkpoint.",
    )
    DOMAIN_MODEL_DEVICE: str = Field(
        default="auto",
        description="Domain classifier device selection: 'auto', 'cuda', or 'cpu'.",
    )
    DOMAIN_MODEL_IMAGE_SIZE: int = Field(
        default=224,
        ge=64,
        description="Square input image size expected by the domain classifier.",
    )
    DOMAIN_TOMATO_ACCEPT_THRESHOLD: float = Field(
        default=0.70,
        ge=0.0,
        le=1.0,
        description="PLACEHOLDER uncalibrated probability threshold to accept tomato_leaf (calibrate after training).",
    )
    DOMAIN_NON_TOMATO_REJECT_THRESHOLD: float = Field(
        default=0.70,
        ge=0.0,
        le=1.0,
        description="PLACEHOLDER uncalibrated probability threshold to reject non_tomato_other (calibrate after training).",
    )
    DOMAIN_ABSTAIN_ON_AMBIGUOUS: bool = Field(
        default=True,
        description="When domain gate is enabled, conservatively abstain on ambiguous probabilities.",
    )

    # Phase 4.5 Step 4: Prediction uncertainty & conservative abstention settings.
    # IMPORTANT: NO independent validation/calibration dataset exists locally yet.
    # EfficientNet-B0 softmax outputs are UNCALIBRATED, and these thresholds are
    # conservative unvalidated defaults designed to avoid aggressive false rejections.
    UNCERTAINTY_THRESHOLDS_VALIDATED: bool = Field(
        default=False,
        description="True only after thresholds are validated on an independent labeled dataset.",
    )
    UNCERTAINTY_ABSTAIN_TOP1_BELOW: float = Field(
        default=0.25,
        ge=0.0,
        le=1.0,
        description="Uncalibrated conservative cutoff: abstain when top-1 score is barely above chance.",
    )
    UNCERTAINTY_ABSTAIN_MARGIN_BELOW: float = Field(
        default=0.05,
        ge=0.0,
        le=1.0,
        description="Uncalibrated conservative cutoff: abstain on near-tied top-1/top-2 scores.",
    )
    UNCERTAINTY_ABSTAIN_NORM_ENTROPY_ABOVE: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Uncalibrated conservative cutoff: abstain on near-uniform normalized entropy.",
    )
    UNCERTAINTY_UNCERTAIN_TOP1_BELOW: float = Field(
        default=0.45,
        ge=0.0,
        le=1.0,
        description="Uncalibrated conservative cutoff: mark uncertain when top-1 score is low.",
    )
    UNCERTAINTY_UNCERTAIN_MARGIN_BELOW: float = Field(
        default=0.12,
        ge=0.0,
        le=1.0,
        description="Uncalibrated conservative cutoff: mark uncertain on narrow top-1/top-2 margin.",
    )
    UNCERTAINTY_UNCERTAIN_NORM_ENTROPY_ABOVE: float = Field(
        default=0.70,
        ge=0.0,
        le=1.0,
        description="Uncalibrated conservative cutoff: mark uncertain on elevated normalized entropy.",
    )

    def resolved_domain_model_path(self) -> Path:
        """Resolve DOMAIN_MODEL_PATH relative to the project root when not absolute."""
        if self.DOMAIN_MODEL_PATH.is_absolute():
            return self.DOMAIN_MODEL_PATH
        return (PROJECT_ROOT / self.DOMAIN_MODEL_PATH).resolve()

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
        default="kisanai_tomato_kb_safe_v2",
        min_length=3,
        description="ChromaDB collection storing safety-approved tomato agricultural knowledge chunks.",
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

    # Phase 4.5 Step 5: Contrastive multilingual E5 query-intent / OOD gate.
    # Tuned strictly on the 78-query calibration split (NOT held-out) using generic
    # EN/HI/TE domain anchors with query->query top-2 mean cosine margin.
    QUERY_OOD_FILTER_ENABLED: bool = Field(
        default=True,
        description="Enable contrastive E5 agricultural-intent OOD filtering before retrieval.",
    )
    QUERY_OOD_TOP_K_ANCHORS: int = Field(
        default=2,
        ge=1,
        le=5,
        description="Number of top positive and negative anchors averaged per query.",
    )
    QUERY_OOD_ACCEPT_MARGIN: float = Field(
        default=0.035,
        ge=-1.0,
        le=1.0,
        description="Minimum (pos - neg) anchor margin to classify a query as in_domain.",
    )
    QUERY_OOD_REJECT_MARGIN: float = Field(
        default=0.010,
        ge=-1.0,
        le=1.0,
        description="Maximum (pos - neg) anchor margin to classify a query as out_of_domain.",
    )
    QUERY_OOD_MIN_POS_SIMILARITY: float = Field(
        default=0.70,
        ge=-1.0,
        le=1.0,
        description="Gentle floor on best positive anchor similarity to catch gibberish/noise.",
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
