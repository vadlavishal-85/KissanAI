"""Reusable validation and inference service for tomato leaf disease prediction."""

import io
import logging
from pathlib import Path
from typing import Optional

from PIL import Image, UnidentifiedImageError

from ..core.config import settings
from ..models.efficientnet_classifier import (
    ModelCompatibilityError,
    ModelLoadError,
    ModelNotFoundError,
    get_classifier,
)
from ..schemas.prediction import ModelMetadata, PredictionClassScore, PredictionData
from .image_domain_service import (
    DomainModelError,
    ImageDomainValidationError,
    validate_tomato_leaf_domain,
)
from .image_quality_service import ImageQualityValidationError, validate_image_quality
from .prediction_uncertainty_service import (
    InvalidProbabilityDistributionError,
    evaluate_prediction_uncertainty,
)

logger = logging.getLogger(__name__)

CONFIDENCE_DISCLAIMER = (
    "Softmax confidence is a relative model score, not a calibrated probability "
    "or guaranteed diagnosis. Consult an agricultural expert before taking "
    "critical crop management decisions."
)


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails safety, format, or integrity checks."""

    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class PredictionServiceError(RuntimeError):
    """Raised when the model cannot be loaded or inference fails unexpectedly."""

    def __init__(self, detail: str, status_code: int = 500) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _validate_upload_metadata(
    filename: Optional[str], content_type: Optional[str]
) -> None:
    """Validate declared MIME type and filename extension before image decoding."""
    allowed_types = {ct.lower() for ct in settings.ALLOWED_IMAGE_CONTENT_TYPES}
    allowed_exts = {ext.lower() for ext in settings.ALLOWED_IMAGE_EXTENSIONS}

    normalized_ct = (content_type or "").split(";")[0].strip().lower()
    ext = Path(filename).suffix.lower() if filename else ""

    if normalized_ct and normalized_ct not in allowed_types:
        raise ImageValidationError(
            "Unsupported image media type. Allowed types: JPEG, PNG, WEBP, BMP.",
            status_code=415,
        )

    if ext and ext not in allowed_exts:
        raise ImageValidationError(
            "Unsupported image file extension. Allowed extensions: .jpg, .jpeg, .png, .webp, .bmp.",
            status_code=415,
        )

    if not normalized_ct and not ext:
        raise ImageValidationError(
            "Image format could not be determined. Provide a valid image file.",
            status_code=415,
        )


def _decode_image_with_mode(
    file_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> tuple[Image.Image, str]:
    """Validate uploaded bytes and decode into an RGB Pillow image plus original mode."""
    if not file_bytes:
        raise ImageValidationError("Uploaded image file is empty.", status_code=400)

    if len(file_bytes) > settings.max_upload_size_bytes:
        raise ImageValidationError(
            f"Uploaded image exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
            status_code=413,
        )

    _validate_upload_metadata(filename=filename, content_type=content_type)

    allowed_formats = {fmt.upper() for fmt in settings.ALLOWED_IMAGE_FORMATS}
    max_pixels = settings.MAX_IMAGE_DIMENSION * settings.MAX_IMAGE_DIMENSION

    try:
        # First pass: verify container integrity without fully allocating pixel buffer.
        with Image.open(io.BytesIO(file_bytes)) as probe:
            image_format = (probe.format or "").upper()
            width, height = probe.size
            if image_format not in allowed_formats:
                raise ImageValidationError(
                    "Unsupported image format. Allowed formats: JPEG, PNG, WEBP, BMP.",
                    status_code=415,
                )
            if (
                width < settings.MIN_IMAGE_DIMENSION
                or height < settings.MIN_IMAGE_DIMENSION
                or width > settings.MAX_IMAGE_DIMENSION
                or height > settings.MAX_IMAGE_DIMENSION
                or width * height > max_pixels
            ):
                raise ImageValidationError(
                    (
                        f"Invalid image dimensions ({width}x{height}). "
                        f"Width and height must be between {settings.MIN_IMAGE_DIMENSION} "
                        f"and {settings.MAX_IMAGE_DIMENSION} pixels."
                    ),
                    status_code=400,
                )
            probe.verify()

        # Second pass: reopen and decode pixel data into RGB mode while preserving original mode.
        with Image.open(io.BytesIO(file_bytes)) as decoded:
            decoded.load()
            original_mode = decoded.mode
            return decoded.convert("RGB"), original_mode
    except ImageValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageValidationError(
            "Image dimensions exceed safe decoding limits.",
            status_code=400,
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageValidationError(
            "Uploaded file is corrupted or not a valid image.",
            status_code=400,
        ) from exc


def validate_and_load_image(
    file_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> Image.Image:
    """Validate uploaded bytes and safely decode them into an RGB Pillow image."""
    image, _ = _decode_image_with_mode(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )
    return image


def validate_and_check_image_quality(
    file_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> Image.Image:
    """Run format/integrity checks followed by pre-inference image-quality validation."""
    image, original_mode = _decode_image_with_mode(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )
    if settings.IMAGE_QUALITY_VALIDATION_ENABLED:
        try:
            validate_image_quality(image, input_mode=original_mode)
        except ImageQualityValidationError as exc:
            raise ImageValidationError(
                detail=exc.detail,
                status_code=exc.status_code,
            ) from exc
    return image


def validate_image_pipeline(
    file_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> Image.Image:
    """Run file validation, Step 2 quality checks, and optional Step 3 domain gate."""
    image = validate_and_check_image_quality(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )
    if settings.IMAGE_DOMAIN_VALIDATION_ENABLED:
        try:
            validate_tomato_leaf_domain(image)
        except ImageDomainValidationError as exc:
            raise ImageValidationError(
                detail=exc.detail,
                status_code=exc.status_code,
            ) from exc
        except DomainModelError as exc:
            logger.error("Tomato-leaf domain model unavailable: %s", exc)
            raise PredictionServiceError(
                "Tomato-leaf domain validation model is currently unavailable.",
                status_code=503,
            ) from exc
    return image


def predict_leaf_disease(
    file_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    top_k: Optional[int] = None,
    validated_image: Optional[Image.Image] = None,
) -> PredictionData:
    """Validate an uploaded tomato leaf image, check quality/domain, and run EfficientNet-B0 inference."""
    image = (
        validated_image
        if validated_image is not None
        else validate_image_pipeline(
            file_bytes=file_bytes,
            filename=filename,
            content_type=content_type,
        )
    )

    try:
        classifier = get_classifier()
        result = classifier.predict(
            image=image,
            top_k=top_k if top_k is not None else settings.TOP_K_PREDICTIONS,
        )
        all_probs = result.get("all_probabilities")
        if all_probs is not None:
            uncertainty = evaluate_prediction_uncertainty(
                probabilities=all_probs,
                expected_num_classes=settings.MODEL_NUM_CLASSES,
                calibration_metadata=result.get("calibration_metadata"),
            )
        else:
            uncertainty = None
    except (ModelNotFoundError, ModelCompatibilityError, ModelLoadError) as exc:
        logger.error("Model unavailable during prediction: %s", exc)
        raise PredictionServiceError(
            "Disease classification model is currently unavailable.",
            status_code=503,
        ) from exc
    except InvalidProbabilityDistributionError as exc:
        logger.error("Invalid probability distribution from classifier: %s", exc)
        raise PredictionServiceError(
            "Model produced an invalid prediction output.",
            status_code=500,
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error during tomato leaf inference.")
        raise PredictionServiceError(
            "An error occurred while analyzing the uploaded image.",
            status_code=500,
        ) from exc

    return PredictionData(
        prediction=PredictionClassScore(**result["prediction"]),
        top_predictions=[PredictionClassScore(**item) for item in result["top_predictions"]],
        model=ModelMetadata(**result["model"]),
        uncertainty=uncertainty,
        disclaimer=CONFIDENCE_DISCLAIMER,
    )
