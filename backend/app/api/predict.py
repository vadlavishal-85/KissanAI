"""Tomato leaf disease image prediction endpoint."""

from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from ..core.config import settings
from ..schemas.common import APIResponse, ErrorResponse
from ..schemas.prediction import PredictionData
from ..services.prediction_service import (
    ImageValidationError,
    PredictionServiceError,
    predict_leaf_disease,
)

router = APIRouter(tags=["Prediction"])

_UPLOAD_READ_CHUNK_BYTES = 1024 * 1024  # 1 MiB


async def _read_bounded_upload(upload: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded bytes in chunks, stopping early if max_bytes is exceeded."""
    chunks: list[bytes] = []
    total = 0
    limit = max_bytes + 1

    while True:
        chunk = await upload.read(min(_UPLOAD_READ_CHUNK_BYTES, limit - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if total > max_bytes:
            break

    return b"".join(chunks)


@router.post(
    "/predict",
    response_model=APIResponse[PredictionData],
    summary="Predict tomato leaf disease",
    description=(
        "Accepts a tomato leaf image upload (multipart/form-data), runs "
        "EfficientNet-B0 (Experiment C) inference across the 10 official tomato "
        "disease classes, and returns top-1 and top-3 model softmax scores."
    ),
    responses={
        400: {"model": ErrorResponse, "description": "Invalid, empty, or corrupted image."},
        413: {"model": ErrorResponse, "description": "Uploaded file exceeds size limit."},
        415: {"model": ErrorResponse, "description": "Unsupported image format."},
        422: {
            "model": ErrorResponse,
            "description": "Image unusable due to blank/uniform content, poor exposure, or severe blur.",
        },
        500: {"model": ErrorResponse, "description": "Unexpected inference error."},
        503: {"model": ErrorResponse, "description": "Model checkpoint unavailable."},
    },
)
async def predict_disease(
    file: UploadFile = File(..., description="Tomato leaf image file (JPEG, PNG, WEBP, BMP)."),
) -> APIResponse[PredictionData]:
    """Validate the uploaded image and return predicted tomato disease scores."""
    try:
        file_bytes = await _read_bounded_upload(file, max_bytes=settings.max_upload_size_bytes)
        prediction_data = await run_in_threadpool(
            predict_leaf_disease,
            file_bytes=file_bytes,
            filename=file.filename,
            content_type=file.content_type,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except PredictionServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    finally:
        await file.close()

    return APIResponse(
        status="success",
        message="Tomato leaf disease prediction completed.",
        data=prediction_data,
    )
