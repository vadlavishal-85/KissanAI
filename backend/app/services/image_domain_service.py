"""Optional tomato-leaf vs non-tomato domain gate for KisanAI (DISABLED BY DEFAULT).

CURRENT STATUS (Phase 4.5, Step 3):
Zero positive (tomato leaf) and zero negative (non-tomato/object) images exist in
this repository. Therefore:
- NO domain model has been trained or activated.
- `IMAGE_DOMAIN_VALIDATION_ENABLED` defaults to `False`.
- Color heuristics and disease-class softmax are NEVER used as domain detectors.
- Enabling this gate without a validated checkpoint (`validated_for_production=True`)
  fails safely with HTTP 503 rather than activating an untrained model.
"""

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Literal, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
from torchvision import transforms
from torchvision.models import efficientnet_b0, mobilenet_v3_small

from ..core.config import settings
from ..models.efficientnet_classifier import IMAGENET_MEAN, IMAGENET_STD, resolve_device

logger = logging.getLogger(__name__)

# Official binary domain class order — index 0 = negative, index 1 = positive tomato leaf.
DOMAIN_CLASS_NAMES: Tuple[str, ...] = ("non_tomato_other", "tomato_leaf")
SUPPORTED_DOMAIN_ARCHITECTURES: Tuple[str, ...] = ("mobilenet_v3_small", "efficientnet_b0")

DomainDecisionStatus = Literal[
    "disabled_no_validated_model",
    "accepted_tomato_leaf",
    "rejected_non_tomato",
    "ambiguous_domain",
]

_DOMAIN_MESSAGES: Dict[str, str] = {
    "rejected_non_tomato": (
        "This image does not appear to be a tomato leaf. "
        "KisanAI currently screens tomato leaves only. Please upload a clear close-up photo of a tomato leaf."
    ),
    "ambiguous_domain": (
        "KisanAI could not reliably confirm whether this image shows a tomato leaf. "
        "Please upload a clearer close-up photograph showing a single tomato leaf against a simple background."
    ),
}


class DomainModelError(RuntimeError):
    """Base error raised when the optional domain-validation model cannot be used."""


class DomainModelNotFoundError(DomainModelError):
    """Raised when the domain gate is enabled but no checkpoint exists."""


class DomainModelCompatibilityError(DomainModelError):
    """Raised when a domain checkpoint is unvalidated or mismatches expected metadata."""


class ImageDomainValidationError(ValueError):
    """Raised when an active, validated domain model rejects or abstains on an image."""

    def __init__(
        self,
        detail: str,
        status: DomainDecisionStatus,
        status_code: int = 422,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status = status
        self.status_code = status_code


@dataclass(frozen=True)
class DomainCheckResult:
    """Outcome of running the optional tomato-leaf domain gate."""

    is_allowed: bool
    status: DomainDecisionStatus
    tomato_probability: Optional[float] = None
    non_tomato_probability: Optional[float] = None
    reason: Optional[str] = None
    model_active: bool = False


def _build_domain_backbone(architecture: str, num_classes: int = 2) -> nn.Module:
    arch = architecture.lower()
    if arch == "mobilenet_v3_small":
        model = mobilenet_v3_small(weights=None)
        in_features = model.classifier[3].in_features
        model.classifier[3] = nn.Linear(in_features, num_classes)
        return model
    if arch == "efficientnet_b0":
        model = efficientnet_b0(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier[1] = nn.Linear(in_features, num_classes)
        return model
    raise DomainModelCompatibilityError(
        f"Unsupported domain model architecture '{architecture}'. "
        f"Allowed: {SUPPORTED_DOMAIN_ARCHITECTURES}."
    )


class TomatoLeafDomainClassifier:
    """Thread-safe wrapper for an optional validated binary tomato-leaf domain model."""

    def __init__(
        self,
        checkpoint_path: Optional[Path] = None,
        device: Optional[str] = None,
        image_size: Optional[int] = None,
    ) -> None:
        self.checkpoint_path = (
            Path(checkpoint_path)
            if checkpoint_path is not None
            else settings.resolved_domain_model_path()
        )
        self.image_size = image_size if image_size is not None else settings.DOMAIN_MODEL_IMAGE_SIZE
        self.device = resolve_device(device if device is not None else settings.DOMAIN_MODEL_DEVICE)
        self.architecture: str = "unknown"
        self.validation_metrics: Dict[str, Any] = {}
        self.transform = transforms.Compose(
            [
                transforms.Resize((self.image_size, self.image_size)),
                transforms.ToTensor(),
                transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            ]
        )
        self._inference_lock = threading.Lock()
        self.model = self._load_model()

    def _validate_checkpoint(self, checkpoint: Dict[str, Any]) -> str:
        if checkpoint.get("validated_for_production") is not True:
            raise DomainModelCompatibilityError(
                "Domain checkpoint is not marked validated_for_production=True. "
                "Untrained or unevaluated domain models cannot be activated."
            )
        arch = str(checkpoint.get("architecture", "")).lower()
        if arch not in SUPPORTED_DOMAIN_ARCHITECTURES:
            raise DomainModelCompatibilityError(
                f"Incompatible domain architecture '{arch}'. Allowed: {SUPPORTED_DOMAIN_ARCHITECTURES}."
            )
        ckpt_classes = checkpoint.get("class_names")
        if tuple(ckpt_classes or ()) != DOMAIN_CLASS_NAMES:
            raise DomainModelCompatibilityError(
                f"Domain checkpoint class_names must match {DOMAIN_CLASS_NAMES}."
            )
        ckpt_input_size = checkpoint.get("input_size")
        if ckpt_input_size is not None and int(ckpt_input_size) != self.image_size:
            raise DomainModelCompatibilityError(
                f"Incompatible domain checkpoint input size: expected {self.image_size}."
            )
        metrics = checkpoint.get("validation_metrics")
        if isinstance(metrics, dict):
            self.validation_metrics = dict(metrics)
        return arch

    def _load_model(self) -> nn.Module:
        if not self.checkpoint_path.is_file():
            logger.error("Domain model checkpoint not found at %s", self.checkpoint_path)
            raise DomainModelNotFoundError("Configured tomato-leaf domain checkpoint is unavailable.")
        try:
            checkpoint = torch.load(
                self.checkpoint_path,
                map_location=torch.device("cpu"),
                weights_only=True,
            )
        except Exception as exc:
            logger.exception("Failed to read domain checkpoint from %s", self.checkpoint_path)
            raise DomainModelError("Failed to deserialize domain model checkpoint.") from exc

        if not isinstance(checkpoint, dict) or "model_state_dict" not in checkpoint:
            raise DomainModelCompatibilityError(
                "Domain checkpoint must be a mapping containing 'model_state_dict'."
            )

        self.architecture = self._validate_checkpoint(checkpoint)
        model = _build_domain_backbone(self.architecture, num_classes=len(DOMAIN_CLASS_NAMES))
        try:
            model.load_state_dict(checkpoint["model_state_dict"], strict=True)
        except RuntimeError as exc:
            raise DomainModelCompatibilityError(
                "Domain model weights are incompatible with the declared architecture."
            ) from exc

        model.to(self.device)
        model.eval()
        return model

    def predict_probabilities(self, image: Image.Image) -> Dict[str, float]:
        """Return raw binary domain probabilities for non_tomato_other and tomato_leaf."""
        rgb = image.convert("RGB") if image.mode != "RGB" else image
        tensor = self.transform(rgb).unsqueeze(0).to(self.device, non_blocking=False)
        with self._inference_lock, torch.inference_mode():
            logits = self.model(tensor)
            probs = F.softmax(logits, dim=1).squeeze(0).cpu().tolist()
        return {
            "non_tomato_other": round(float(probs[0]), 6),
            "tomato_leaf": round(float(probs[1]), 6),
        }


_domain_lock = threading.Lock()
_domain_instance: Optional[Any] = None


def get_domain_classifier() -> TomatoLeafDomainClassifier:
    """Return the lazily initialized singleton domain classifier."""
    global _domain_instance
    if _domain_instance is None:
        with _domain_lock:
            if _domain_instance is None:
                _domain_instance = TomatoLeafDomainClassifier()
    return _domain_instance


def set_domain_classifier(classifier: Optional[Any]) -> None:
    """Override the singleton domain classifier (intended for testing/injection)."""
    global _domain_instance
    with _domain_lock:
        _domain_instance = classifier


def reset_domain_classifier() -> None:
    """Clear the cached singleton domain classifier."""
    set_domain_classifier(None)


def check_tomato_leaf_domain(
    image: Image.Image,
    enabled: Optional[bool] = None,
    classifier: Optional[Any] = None,
) -> DomainCheckResult:
    """Evaluate domain gate safely; disabled by default until a validated model exists."""
    is_enabled = settings.IMAGE_DOMAIN_VALIDATION_ENABLED if enabled is None else enabled

    if not is_enabled:
        return DomainCheckResult(
            is_allowed=True,
            status="disabled_no_validated_model",
            model_active=False,
        )

    active_classifier = classifier if classifier is not None else get_domain_classifier()
    probs = active_classifier.predict_probabilities(image)
    p_non_tomato = float(probs["non_tomato_other"])
    p_tomato = float(probs["tomato_leaf"])

    # Note: these thresholds are PLACEHOLDERS and MUST be calibrated on held-out real data.
    if p_tomato >= settings.DOMAIN_TOMATO_ACCEPT_THRESHOLD and p_tomato > p_non_tomato:
        return DomainCheckResult(
            is_allowed=True,
            status="accepted_tomato_leaf",
            tomato_probability=p_tomato,
            non_tomato_probability=p_non_tomato,
            model_active=True,
        )

    if p_non_tomato >= settings.DOMAIN_NON_TOMATO_REJECT_THRESHOLD and p_non_tomato > p_tomato:
        return DomainCheckResult(
            is_allowed=False,
            status="rejected_non_tomato",
            tomato_probability=p_tomato,
            non_tomato_probability=p_non_tomato,
            reason=_DOMAIN_MESSAGES["rejected_non_tomato"],
            model_active=True,
        )

    # Low-confidence / ambiguous band: handle conservatively.
    if settings.DOMAIN_ABSTAIN_ON_AMBIGUOUS:
        return DomainCheckResult(
            is_allowed=False,
            status="ambiguous_domain",
            tomato_probability=p_tomato,
            non_tomato_probability=p_non_tomato,
            reason=_DOMAIN_MESSAGES["ambiguous_domain"],
            model_active=True,
        )

    return DomainCheckResult(
        is_allowed=True,
        status="ambiguous_domain",
        tomato_probability=p_tomato,
        non_tomato_probability=p_non_tomato,
        reason=_DOMAIN_MESSAGES["ambiguous_domain"],
        model_active=True,
    )


def validate_tomato_leaf_domain(
    image: Image.Image,
    enabled: Optional[bool] = None,
    classifier: Optional[Any] = None,
) -> DomainCheckResult:
    """Run domain check and raise ImageDomainValidationError when active and rejected/ambiguous."""
    result = check_tomato_leaf_domain(image=image, enabled=enabled, classifier=classifier)
    if not result.is_allowed:
        raise ImageDomainValidationError(
            detail=result.reason or _DOMAIN_MESSAGES["ambiguous_domain"],
            status=result.status,
            status_code=422,
        )
    return result
