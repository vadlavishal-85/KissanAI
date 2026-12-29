"""Deterministic pre-inference image-quality validation for KisanAI.

Uses existing OpenCV and NumPy dependencies (no new packages or model downloads).

IMPORTANT CALIBRATION NOTICE:
All default thresholds in Settings are **PROVISIONAL** and calibrated against
synthetic control images because zero real tomato field images currently exist in
this repository's `data/` directory. They are intentionally conservative to avoid
falsely rejecting valid shadowed, sunlit, softly focused, or grayscale leaf photos.
"""

from dataclasses import dataclass
from typing import Literal, Optional

import cv2
import numpy as np
from PIL import Image

from ..core.config import settings

QualityFailureCode = Literal[
    "invalid_image_data",
    "invalid_dimensions",
    "blank_black_image",
    "blank_white_image",
    "blank_green_image",
    "uniform_image",
    "too_dark_image",
    "overexposed_image",
    "blurry_image",
]

_FARMER_MESSAGES: dict[QualityFailureCode, str] = {
    "invalid_image_data": (
        "The uploaded image could not be read properly. Please upload a clear tomato leaf photo."
    ),
    "invalid_dimensions": (
        "The uploaded image is too small or has unusable dimensions. "
        "Please upload a clearer, higher-resolution tomato leaf photo."
    ),
    "blank_black_image": (
        "The uploaded image appears completely black or blank. "
        "Please take a clear photo of a tomato leaf in good lighting and try again."
    ),
    "blank_white_image": (
        "The uploaded image appears completely white or blank. "
        "Please retake a clear photo of a tomato leaf without glare and try again."
    ),
    "blank_green_image": (
        "The uploaded image appears to be a solid or nearly flat green surface with no leaf detail. "
        "Please upload a clear close-up photo showing a real tomato leaf."
    ),
    "uniform_image": (
        "The uploaded image is nearly uniform and does not contain enough leaf detail to analyze. "
        "Please upload a clear close-up photograph of a tomato leaf."
    ),
    "too_dark_image": (
        "The uploaded image is too dark to inspect leaf symptoms reliably. "
        "Please retake the photo in brighter, even lighting and try again."
    ),
    "overexposed_image": (
        "The uploaded image is overly bright or washed out, hiding leaf details. "
        "Please retake the photo away from harsh glare or direct flash and try again."
    ),
    "blurry_image": (
        "The uploaded image is too blurry or lacks visible detail for reliable screening. "
        "Please hold the camera steady and upload a sharper close-up photo of the tomato leaf."
    ),
}


@dataclass(frozen=True)
class ImageQualityMetrics:
    """Computed statistical and sharpness metrics for a decoded image."""

    width: int
    height: int
    input_mode: str
    is_grayscale_input: bool
    mean_brightness: float
    brightness_std: float
    rgb_channel_std_max: float
    mean_r: float
    mean_g: float
    mean_b: float
    dark_pixel_fraction: float
    bright_pixel_fraction: float
    laplacian_variance: float
    edge_density: float


@dataclass(frozen=True)
class ImageQualityResult:
    """Outcome of pre-inference image-quality assessment."""

    is_usable: bool
    failure_code: Optional[QualityFailureCode]
    reason: Optional[str]
    metrics: ImageQualityMetrics


class ImageQualityValidationError(ValueError):
    """Raised when a decoded image fails usability/quality screening."""

    def __init__(
        self,
        detail: str,
        failure_code: QualityFailureCode,
        metrics: Optional[ImageQualityMetrics] = None,
        status_code: int = 422,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.failure_code = failure_code
        self.metrics = metrics
        self.status_code = status_code


def _compute_metrics(image: Image.Image, input_mode: Optional[str] = None) -> ImageQualityMetrics:
    """Compute exposure, color-variation, uniformity, and Laplacian sharpness metrics."""
    effective_mode = (input_mode or image.mode or "UNKNOWN").upper()
    is_gray = effective_mode in ("L", "LA", "1", "I", "F")
    rgb_image = image.convert("RGB") if image.mode != "RGB" else image
    rgb = np.asarray(rgb_image, dtype=np.uint8)

    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.size == 0:
        raise ImageQualityValidationError(
            detail=_FARMER_MESSAGES["invalid_image_data"],
            failure_code="invalid_image_data",
            status_code=422,
        )

    height, width = int(rgb.shape[0]), int(rgb.shape[1])
    if width < settings.MIN_IMAGE_DIMENSION or height < settings.MIN_IMAGE_DIMENSION:
        raise ImageQualityValidationError(
            detail=_FARMER_MESSAGES["invalid_dimensions"],
            failure_code="invalid_dimensions",
            status_code=400,
        )

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    max_side = settings.QUALITY_MAX_WORKING_DIMENSION
    if max(height, width) > max_side:
        scale = max_side / float(max(height, width))
        work_w = max(1, int(round(width * scale)))
        work_h = max(1, int(round(height * scale)))
        work_gray = cv2.resize(gray, (work_w, work_h), interpolation=cv2.INTER_AREA)
    else:
        work_gray = gray

    mean_brightness = float(np.mean(gray))
    brightness_std = float(np.std(gray))
    mean_r = float(np.mean(rgb[:, :, 0]))
    mean_g = float(np.mean(rgb[:, :, 1]))
    mean_b = float(np.mean(rgb[:, :, 2]))
    rgb_channel_std_max = float(
        max(np.std(rgb[:, :, 0]), np.std(rgb[:, :, 1]), np.std(rgb[:, :, 2]))
    )
    dark_pixel_fraction = float(np.mean(gray < settings.QUALITY_DARK_PIXEL_THRESHOLD))
    bright_pixel_fraction = float(np.mean(gray > settings.QUALITY_BRIGHT_PIXEL_THRESHOLD))
    laplacian_variance = float(cv2.Laplacian(work_gray, cv2.CV_64F).var())
    edge_density = float(np.mean(cv2.Canny(work_gray, 50, 150) > 0))

    return ImageQualityMetrics(
        width=width,
        height=height,
        input_mode=effective_mode,
        is_grayscale_input=is_gray,
        mean_brightness=round(mean_brightness, 3),
        brightness_std=round(brightness_std, 3),
        rgb_channel_std_max=round(rgb_channel_std_max, 3),
        mean_r=round(mean_r, 3),
        mean_g=round(mean_g, 3),
        mean_b=round(mean_b, 3),
        dark_pixel_fraction=round(dark_pixel_fraction, 4),
        bright_pixel_fraction=round(bright_pixel_fraction, 4),
        laplacian_variance=round(laplacian_variance, 3),
        edge_density=round(edge_density, 4),
    )


def _classify_uniform_failure(metrics: ImageQualityMetrics) -> QualityFailureCode:
    if metrics.mean_brightness <= 5.0:
        return "blank_black_image"
    if metrics.mean_brightness <= settings.QUALITY_MIN_MEAN_BRIGHTNESS:
        return "too_dark_image"
    if metrics.mean_brightness >= 250.0:
        return "blank_white_image"
    if metrics.mean_brightness >= settings.QUALITY_MAX_MEAN_BRIGHTNESS:
        return "overexposed_image"
    if metrics.mean_g > metrics.mean_r + 15.0 and metrics.mean_g > metrics.mean_b + 15.0:
        return "blank_green_image"
    return "uniform_image"


def assess_image_quality(
    image: Image.Image,
    input_mode: Optional[str] = None,
) -> ImageQualityResult:
    """Evaluate blank/uniformity, exposure, and Laplacian blur metrics without raising."""
    metrics = _compute_metrics(image, input_mode=input_mode)

    # A. Blank or nearly uniform images (must run before blur/exposure so flat frames
    #    with ±2 pixel jitter are rejected even if high-frequency noise raises Laplacian).
    if (
        metrics.brightness_std < settings.QUALITY_MIN_BRIGHTNESS_STD
        and metrics.rgb_channel_std_max < settings.QUALITY_MIN_RGB_CHANNEL_STD
    ):
        code = _classify_uniform_failure(metrics)
        return ImageQualityResult(
            is_usable=False,
            failure_code=code,
            reason=_FARMER_MESSAGES[code],
            metrics=metrics,
        )

    # B. Exposure validation (conservative: preserves naturally shadowed/sunlit leaves).
    if metrics.mean_brightness < settings.QUALITY_MIN_MEAN_BRIGHTNESS or (
        metrics.dark_pixel_fraction > settings.QUALITY_MAX_DARK_PIXEL_FRACTION
        and metrics.mean_brightness < settings.QUALITY_DARK_FALLBACK_MEAN_BRIGHTNESS
    ):
        return ImageQualityResult(
            is_usable=False,
            failure_code="too_dark_image",
            reason=_FARMER_MESSAGES["too_dark_image"],
            metrics=metrics,
        )

    if metrics.mean_brightness > settings.QUALITY_MAX_MEAN_BRIGHTNESS or (
        metrics.bright_pixel_fraction > settings.QUALITY_MAX_BRIGHT_PIXEL_FRACTION
        and metrics.mean_brightness > settings.QUALITY_BRIGHT_FALLBACK_MEAN_BRIGHTNESS
    ):
        return ImageQualityResult(
            is_usable=False,
            failure_code="overexposed_image",
            reason=_FARMER_MESSAGES["overexposed_image"],
            metrics=metrics,
        )

    # C. Sharpness / blur check (isotropic Laplacian variance; provisional threshold).
    if metrics.laplacian_variance < settings.QUALITY_MIN_LAPLACIAN_VARIANCE:
        return ImageQualityResult(
            is_usable=False,
            failure_code="blurry_image",
            reason=_FARMER_MESSAGES["blurry_image"],
            metrics=metrics,
        )

    return ImageQualityResult(
        is_usable=True,
        failure_code=None,
        reason=None,
        metrics=metrics,
    )


def validate_image_quality(
    image: Image.Image,
    input_mode: Optional[str] = None,
) -> ImageQualityResult:
    """Assess image quality and raise ImageQualityValidationError if unusable."""
    result = assess_image_quality(image, input_mode=input_mode)
    if not result.is_usable and result.failure_code is not None:
        raise ImageQualityValidationError(
            detail=result.reason or _FARMER_MESSAGES[result.failure_code],
            failure_code=result.failure_code,
            metrics=result.metrics,
            status_code=422,
        )
    return result
