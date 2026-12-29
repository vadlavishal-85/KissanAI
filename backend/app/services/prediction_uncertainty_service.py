"""Prediction uncertainty analysis and conservative abstention for KisanAI.

IMPORTANT TERMINOLOGY & CALIBRATION NOTICE:
EfficientNet-B0 (Experiment C) currently has **no** temperature scaling, ECE, or
independent validation calibration metadata in its checkpoint, and zero real labeled
validation images exist locally in `data/`. Therefore:
- Softmax outputs are **uncalibrated model scores**, NOT calibrated diagnostic probabilities.
- High top-1 score or large top-1/top-2 margin is NOT proof of diagnostic correctness.
- Default abstention thresholds in Settings are conservative, **unvalidated** safeguards
  intended to prevent near-uniform or near-tied predictions from driving disease advice.
"""

import math
from typing import List, Mapping, Optional, Sequence

from ..core.config import settings
from ..schemas.prediction import PredictionStatus, PredictionUncertainty

_SUM_TOLERANCE = 0.01
_NEG_TOLERANCE = 1e-6


class InvalidProbabilityDistributionError(ValueError):
    """Raised when model output probabilities are non-finite, negative, or invalid."""


def _validate_and_normalize_probabilities(
    probabilities: Sequence[float],
    expected_num_classes: Optional[int] = None,
) -> List[float]:
    """Validate finiteness, non-negativity, shape, and unit-sum of probabilities."""
    if probabilities is None or len(probabilities) < 2:
        raise InvalidProbabilityDistributionError(
            "Probability distribution must contain at least 2 classes."
        )
    if expected_num_classes is not None and len(probabilities) != expected_num_classes:
        raise InvalidProbabilityDistributionError(
            f"Expected {expected_num_classes} class probabilities, got {len(probabilities)}."
        )

    cleaned: List[float] = []
    for raw in probabilities:
        val = float(raw)
        if not math.isfinite(val):
            raise InvalidProbabilityDistributionError(
                "Probability distribution contains NaN or infinite values."
            )
        if val < -_NEG_TOLERANCE:
            raise InvalidProbabilityDistributionError(
                "Probability distribution contains negative probability values."
            )
        cleaned.append(0.0 if val < 0.0 else val)

    total = sum(cleaned)
    if not math.isfinite(total) or abs(total - 1.0) > _SUM_TOLERANCE:
        raise InvalidProbabilityDistributionError(
            f"Probability distribution must sum to ~1.0 (got {total:.6f})."
        )

    if total == 0.0:
        raise InvalidProbabilityDistributionError("Probability distribution sums to zero.")

    # Normalize minor floating-point drift cleanly.
    return [v / total for v in cleaned]


def compute_entropy(probabilities: Sequence[float]) -> tuple[float, float]:
    """Compute Shannon predictive entropy H(p) in nats and normalized entropy H(p)/ln(K)."""
    num_classes = len(probabilities)
    max_entropy = math.log(num_classes)
    entropy = 0.0
    for p in probabilities:
        if p > 0.0:
            entropy -= p * math.log(p)
    # Clamp numerical rounding edges strictly to [0, max_entropy].
    entropy = max(0.0, min(max_entropy, entropy))
    normalized = entropy / max_entropy if max_entropy > 0.0 else 0.0
    return entropy, max(0.0, min(1.0, normalized))


def evaluate_prediction_uncertainty(
    probabilities: Sequence[float],
    expected_num_classes: Optional[int] = None,
    calibration_metadata: Optional[Mapping[str, object]] = None,
) -> PredictionUncertainty:
    """Compute top-1, top-2, margin, entropy, and conservative abstention decision."""
    probs = _validate_and_normalize_probabilities(
        probabilities=probabilities,
        expected_num_classes=expected_num_classes,
    )
    num_classes = len(probs)
    sorted_probs = sorted(probs, reverse=True)
    top1 = sorted_probs[0]
    top2 = sorted_probs[1]
    margin = max(0.0, top1 - top2)
    entropy, norm_entropy = compute_entropy(probs)

    # Check genuine calibration metadata (never assume calibrated without explicit proof).
    has_calibration = bool(
        calibration_metadata
        and calibration_metadata.get("is_calibrated") is True
        and calibration_metadata.get("temperature") is not None
    )
    calibration_status = (
        "calibrated_temperature_scaled"
        if has_calibration
        else "uncalibrated_no_validation_data"
    )
    thresholds_validated = bool(settings.UNCERTAINTY_THRESHOLDS_VALIDATED)

    abstain_reasons: List[str] = []
    if top1 < settings.UNCERTAINTY_ABSTAIN_TOP1_BELOW:
        abstain_reasons.append(
            f"Top-1 uncalibrated model score ({top1:.3f}) is below the conservative abstention floor "
            f"({settings.UNCERTAINTY_ABSTAIN_TOP1_BELOW:.2f})."
        )
    if margin < settings.UNCERTAINTY_ABSTAIN_MARGIN_BELOW:
        abstain_reasons.append(
            f"Top-1/top-2 prediction margin ({margin:.3f}) indicates near-tied classes "
            f"(below {settings.UNCERTAINTY_ABSTAIN_MARGIN_BELOW:.2f})."
        )
    if norm_entropy > settings.UNCERTAINTY_ABSTAIN_NORM_ENTROPY_ABOVE:
        abstain_reasons.append(
            f"Normalized predictive entropy ({norm_entropy:.3f}) indicates near-uniform uncertainty "
            f"(above {settings.UNCERTAINTY_ABSTAIN_NORM_ENTROPY_ABOVE:.2f})."
        )

    uncertain_reasons: List[str] = []
    if top1 < settings.UNCERTAINTY_UNCERTAIN_TOP1_BELOW:
        uncertain_reasons.append(
            f"Top-1 uncalibrated model score ({top1:.3f}) is below the conservative caution threshold "
            f"({settings.UNCERTAINTY_UNCERTAIN_TOP1_BELOW:.2f})."
        )
    if margin < settings.UNCERTAINTY_UNCERTAIN_MARGIN_BELOW:
        uncertain_reasons.append(
            f"Top-1/top-2 prediction margin ({margin:.3f}) is narrow "
            f"(below {settings.UNCERTAINTY_UNCERTAIN_MARGIN_BELOW:.2f})."
        )
    if norm_entropy > settings.UNCERTAINTY_UNCERTAIN_NORM_ENTROPY_ABOVE:
        uncertain_reasons.append(
            f"Normalized predictive entropy ({norm_entropy:.3f}) is elevated "
            f"(above {settings.UNCERTAINTY_UNCERTAIN_NORM_ENTROPY_ABOVE:.2f})."
        )

    if abstain_reasons:
        status: PredictionStatus = "abstained"
        is_reliable = False
        reasons = abstain_reasons
        message = (
            "The model prediction is too uncertain to identify a tomato leaf disease reliably. "
            "No disease-specific advice will be retrieved. Please upload a clearer close-up photo "
            "of the affected leaf or consult an agricultural expert."
        )
    elif uncertain_reasons:
        status = "uncertain"
        is_reliable = False
        reasons = uncertain_reasons
        message = (
            "The model could not confidently distinguish between candidate tomato conditions. "
            "No disease-specific evidence was retrieved. Please retake a clearer, well-lit "
            "close-up photograph of the leaf or consult an agricultural expert."
        )
    else:
        status = "accepted"
        is_reliable = True
        reasons = []
        message = (
            "Prediction passed conservative uncalibrated uncertainty checks. "
            "Scores remain uncalibrated model indicators, not guaranteed diagnoses."
        )

    return PredictionUncertainty(
        status=status,
        is_reliable_for_advisory=is_reliable,
        top1_score=round(top1, 6),
        top2_score=round(top2, 6),
        margin=round(margin, 6),
        entropy=round(entropy, 6),
        normalized_entropy=round(norm_entropy, 6),
        num_classes=num_classes,
        is_calibrated=has_calibration,
        thresholds_validated=thresholds_validated,
        calibration_status=calibration_status,
        prediction_consistency="not_available_single_pass",
        reasons=reasons,
        message=message,
    )
