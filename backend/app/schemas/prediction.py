"""Pydantic schemas for tomato leaf disease prediction endpoints."""

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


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
    disclaimer: str = Field(
        ...,
        description="Interpretation notice for softmax confidence scores.",
    )
