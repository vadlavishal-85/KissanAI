"""Pydantic schemas for tomato leaf disease prediction endpoints."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

PredictionStatus = Literal["accepted", "uncertain", "abstained"]


class PredictionUncertainty(BaseModel):
    """Uncalibrated prediction uncertainty metrics and conservative abstention decision."""

    status: PredictionStatus = Field(
        ..., description="Uncertainty decision: 'accepted', 'uncertain', or 'abstained'."
    )
    is_reliable_for_advisory: bool = Field(
        ...,
        description="True only when status is 'accepted' (subject to all other safety gates).",
    )
    top1_score: float = Field(
        ..., ge=0.0, le=1.0, description="Highest uncalibrated softmax model score."
    )
    top2_score: float = Field(
        ..., ge=0.0, le=1.0, description="Second-highest uncalibrated softmax model score."
    )
    margin: float = Field(
        ..., ge=0.0, le=1.0, description="Difference between top-1 and top-2 model scores."
    )
    entropy: float = Field(
        ..., ge=0.0, description="Shannon predictive entropy in nats over the full distribution."
    )
    normalized_entropy: float = Field(
        ..., ge=0.0, le=1.0, description="Entropy divided by ln(num_classes)."
    )
    num_classes: int = Field(..., ge=2, description="Number of output classes evaluated.")
    is_calibrated: bool = Field(
        default=False,
        description="Whether the underlying model has verified calibration metadata.",
    )
    thresholds_validated: bool = Field(
        default=False,
        description="Whether uncertainty thresholds were validated on independent labeled data.",
    )
    calibration_status: str = Field(
        ..., description="Explicit calibration status label."
    )
    prediction_consistency: str = Field(
        default="not_available_single_pass",
        description="Consistency measurement status (single-pass inference avoids extra cost).",
    )
    reasons: List[str] = Field(
        default_factory=list,
        description="Specific conditions triggering 'uncertain' or 'abstained'.",
    )
    message: str = Field(
        ..., description="Farmer-friendly explanation of the uncertainty outcome."
    )


class PredictionClassScore(BaseModel):
    """Single class prediction score returned by the vision model."""

    class_index: int = Field(
        ..., ge=0, le=9, description="Official model output class index (0-9)."
    )
    class_name: str = Field(
        ..., description="Official Experiment C training class label."
    )
    disease_name: str = Field(
        ..., description="Human-readable tomato disease or health label."
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description=(
            "Model softmax score for this class (0.0-1.0). "
            "Not a calibrated probability of diagnosis."
        ),
    )


class ModelMetadata(BaseModel):
    """Metadata describing the loaded classification model."""

    architecture: str = Field(..., description="Model architecture name.")
    experiment: str = Field(..., description="Training experiment identifier.")
    input_size: int = Field(..., description="Square input image size in pixels.")
    num_classes: int = Field(..., description="Number of output classes.")
    device: str = Field(..., description="Execution device (e.g., cuda or cpu).")
    best_epoch: Optional[int] = Field(
        default=None, description="Best training epoch recorded in the checkpoint."
    )


class PredictionData(BaseModel):
    """Payload returned inside APIResponse.data for image predictions."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "prediction": {
                    "class_index": 1,
                    "class_name": "Tomato___Early_blight",
                    "disease_name": "Early Blight",
                    "confidence": 0.92,
                },
                "top_predictions": [
                    {
                        "class_index": 1,
                        "class_name": "Tomato___Early_blight",
                        "disease_name": "Early Blight",
                        "confidence": 0.92,
                    }
                ],
                "model": {
                    "architecture": "EfficientNet-B0",
                    "experiment": "Experiment C",
                    "input_size": 224,
                    "num_classes": 10,
                    "device": "cuda",
                    "best_epoch": 8,
                },
                "disclaimer": (
                    "Softmax confidence is a relative model score, not a calibrated "
                    "probability or guaranteed diagnosis. Consult an agricultural "
                    "expert for field decisions."
                ),
            }
        }
    )

    prediction: PredictionClassScore = Field(
        ..., description="Highest-scoring predicted class."
    )
    top_predictions: List[PredictionClassScore] = Field(
        ..., description="Top-k predicted classes ordered by descending score."
    )
    model: ModelMetadata = Field(..., description="Loaded model metadata.")
    uncertainty: Optional[PredictionUncertainty] = Field(
        default=None,
        description="Uncalibrated prediction uncertainty metrics and abstention outcome.",
    )
    disclaimer: str = Field(
        ...,
        description="Interpretation notice for softmax confidence scores.",
    )
