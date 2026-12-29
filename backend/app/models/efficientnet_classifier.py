"""EfficientNet-B0 (Experiment C) model loader and inference wrapper for KisanAI."""

import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
from torchvision import transforms
from torchvision.models import efficientnet_b0

from ..core.config import settings

logger = logging.getLogger(__name__)

# Official Experiment C 10-class index mapping — do not reorder or rename.
CLASS_NAMES: Tuple[str, ...] = (
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy",
)

READABLE_DISEASE_NAMES: Dict[str, str] = {
    "Tomato___Bacterial_spot": "Bacterial Spot",
    "Tomato___Early_blight": "Early Blight",
    "Tomato___Late_blight": "Late Blight",
    "Tomato___Leaf_Mold": "Leaf Mold",
    "Tomato___Septoria_leaf_spot": "Septoria Leaf Spot",
    "Tomato___Spider_mites Two-spotted_spider_mite": "Two-Spotted Spider Mite",
    "Tomato___Target_Spot": "Target Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": "Tomato Yellow Leaf Curl Virus",
    "Tomato___Tomato_mosaic_virus": "Tomato Mosaic Virus",
    "Tomato___healthy": "Healthy",
}

IMAGENET_MEAN: Tuple[float, float, float] = (0.485, 0.456, 0.406)
IMAGENET_STD: Tuple[float, float, float] = (0.229, 0.224, 0.225)
EXPECTED_CHECKPOINT_ARCHITECTURE = "efficientnet_b0"


class ModelLoadError(RuntimeError):
    """Base error raised when the trained model cannot be loaded."""


class ModelNotFoundError(ModelLoadError):
    """Raised when the configured model checkpoint file does not exist."""


class ModelCompatibilityError(ModelLoadError):
    """Raised when a checkpoint does not match expected architecture or classes."""


def build_inference_transform(image_size: int = 224) -> transforms.Compose:
    """Build deterministic preprocessing transform matching Experiment C training."""
    return transforms.Compose(
        [
            transforms.Resize((image_size, image_size)),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )


def resolve_device(requested_device: str = "auto") -> torch.device:
    """Select CUDA when available and requested, falling back cleanly to CPU."""
    choice = (requested_device or "auto").strip().lower()
    if choice == "cpu":
        return torch.device("cpu")
    if choice == "cuda":
        if torch.cuda.is_available():
            return torch.device("cuda")
        logger.warning(
            "MODEL_DEVICE='cuda' was requested, but CUDA is unavailable. Falling back to CPU."
        )
        return torch.device("cpu")
    if choice == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")

    logger.warning(
        "Unrecognized MODEL_DEVICE value '%s'. Using automatic device selection.",
        choice,
    )
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


class EfficientNetTomatoClassifier:
    """Thread-safe inference wrapper around KisanAI's EfficientNet-B0 Experiment C model."""

    def __init__(
        self,
        checkpoint_path: Optional[Path] = None,
        device: Optional[str] = None,
        image_size: Optional[int] = None,
        num_classes: Optional[int] = None,
    ) -> None:
        self.checkpoint_path = (
            Path(checkpoint_path) if checkpoint_path is not None else settings.resolved_model_path()
        )
        self.image_size = image_size if image_size is not None else settings.MODEL_IMAGE_SIZE
        self.num_classes = num_classes if num_classes is not None else settings.MODEL_NUM_CLASSES
        self.device = resolve_device(device if device is not None else settings.MODEL_DEVICE)
        self.class_names: Tuple[str, ...] = CLASS_NAMES
        self.architecture: str = settings.MODEL_ARCHITECTURE
        self.experiment: str = settings.MODEL_EXPERIMENT
        self.best_epoch: Optional[int] = None
        self.calibration_metadata: Dict[str, Any] = {}
        self.transform = build_inference_transform(self.image_size)
        self._inference_lock = threading.Lock()
        self.model = self._load_model()

    def _validate_checkpoint_metadata(self, checkpoint: Dict[str, Any]) -> None:
        """Validate architecture, input size, and exact class ordering in the checkpoint."""
        ckpt_arch = checkpoint.get("architecture")
        if ckpt_arch is not None and str(ckpt_arch).lower() != EXPECTED_CHECKPOINT_ARCHITECTURE:
            raise ModelCompatibilityError(
                f"Incompatible checkpoint architecture: expected {EXPECTED_CHECKPOINT_ARCHITECTURE}."
            )

        ckpt_input_size = checkpoint.get("input_size")
        if ckpt_input_size is not None and int(ckpt_input_size) != self.image_size:
            raise ModelCompatibilityError(
                f"Incompatible checkpoint input size: expected {self.image_size}."
            )

        ckpt_classes = checkpoint.get("class_names")
        if ckpt_classes is not None and tuple(ckpt_classes) != self.class_names:
            raise ModelCompatibilityError(
                "Checkpoint class_names do not match the official 10-class mapping."
            )

        ckpt_class_to_idx = checkpoint.get("class_to_idx")
        if ckpt_class_to_idx is not None:
            expected_mapping = {name: idx for idx, name in enumerate(self.class_names)}
            if dict(ckpt_class_to_idx) != expected_mapping:
                raise ModelCompatibilityError(
                    "Checkpoint class_to_idx does not match the official 10-class mapping."
                )

    def _load_model(self) -> nn.Module:
        """Load the Experiment C checkpoint onto CPU first, validate, and move to device."""
        if not self.checkpoint_path.is_file():
            logger.error("Model checkpoint not found at %s", self.checkpoint_path)
            raise ModelNotFoundError("Configured model checkpoint is unavailable.")

        try:
            checkpoint = torch.load(
                self.checkpoint_path,
                map_location=torch.device("cpu"),
                weights_only=True,
            )
        except Exception as exc:
            logger.exception("Failed to read model checkpoint from %s", self.checkpoint_path)
            raise ModelLoadError("Failed to deserialize the model checkpoint.") from exc

        if not isinstance(checkpoint, dict) or "model_state_dict" not in checkpoint:
            raise ModelCompatibilityError(
                "Checkpoint does not contain the expected 'model_state_dict' entry."
            )

        self._validate_checkpoint_metadata(checkpoint)
        best_epoch = checkpoint.get("best_epoch")
        self.best_epoch = int(best_epoch) if best_epoch is not None else None
        # Capture calibration metadata only if genuinely present (Experiment C has none).
        raw_temp = checkpoint.get("temperature")
        if raw_temp is not None and checkpoint.get("is_calibrated") is True:
            self.calibration_metadata = {
                "is_calibrated": True,
                "temperature": float(raw_temp),
            }
        else:
            self.calibration_metadata = {}

        state_dict = checkpoint["model_state_dict"]
        if not isinstance(state_dict, dict):
            raise ModelCompatibilityError("Checkpoint 'model_state_dict' must be a mapping.")

        model = efficientnet_b0(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier[1] = nn.Linear(in_features, self.num_classes)

        try:
            model.load_state_dict(state_dict, strict=True)
        except RuntimeError as exc:
            logger.exception("State dict mismatch while loading EfficientNet-B0 checkpoint.")
            raise ModelCompatibilityError(
                "Model weights are incompatible with EfficientNet-B0 (10 classes)."
            ) from exc

        model.to(self.device)
        model.eval()
        logger.info(
            "Loaded %s (%s) on device=%s from %s (best_epoch=%s)",
            self.architecture,
            self.experiment,
            self.device,
            self.checkpoint_path.name,
            self.best_epoch,
        )
        return model

    def preprocess(self, image: Image.Image) -> torch.Tensor:
        """Convert a PIL image to RGB and apply deterministic eval transforms."""
        rgb_image = image.convert("RGB") if image.mode != "RGB" else image
        tensor = self.transform(rgb_image)
        return tensor.unsqueeze(0)

    def predict(self, image: Image.Image, top_k: int = 3) -> Dict[str, Any]:
        """Run inference on a single PIL image and return top-1 and top-k scores."""
        if not 1 <= top_k <= self.num_classes:
            top_k = min(max(top_k, 1), self.num_classes)

        input_tensor = self.preprocess(image).to(self.device, non_blocking=False)
        with self._inference_lock, torch.inference_mode():
            logits = self.model(input_tensor)
            probabilities = F.softmax(logits, dim=1).squeeze(0).cpu()

        top_scores, top_indices = torch.topk(probabilities, k=top_k)
        top_predictions: List[Dict[str, Any]] = []
        for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
            class_name = self.class_names[idx]
            top_predictions.append(
                {
                    "class_index": idx,
                    "class_name": class_name,
                    "disease_name": READABLE_DISEASE_NAMES[class_name],
                    "confidence": round(float(score), 6),
                }
            )

        return {
            "prediction": top_predictions[0],
            "top_predictions": top_predictions,
            "all_probabilities": [float(p) for p in probabilities.tolist()],
            "calibration_metadata": dict(self.calibration_metadata),
            "model": {
                "architecture": self.architecture,
                "experiment": self.experiment,
                "input_size": self.image_size,
                "num_classes": self.num_classes,
                "device": self.device.type,
                "best_epoch": self.best_epoch,
            },
        }


_classifier_lock = threading.Lock()
_classifier_instance: Optional[EfficientNetTomatoClassifier] = None


def get_classifier() -> EfficientNetTomatoClassifier:
    """Return the lazily initialized singleton EfficientNetTomatoClassifier."""
    global _classifier_instance
    if _classifier_instance is None:
        with _classifier_lock:
            if _classifier_instance is None:
                _classifier_instance = EfficientNetTomatoClassifier()
    return _classifier_instance


def reset_classifier() -> None:
    """Clear the cached singleton classifier instance (intended for testing)."""
    global _classifier_instance
    with _classifier_lock:
        _classifier_instance = None
