"""Unified tomato leaf image prediction-to-retrieval endpoint."""

from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from ..core.config import settings
from ..schemas.advisory import AnalyzeData
from ..schemas.common import APIResponse, ErrorResponse
from ..services.advisory_service import analyze_leaf_image
from ..services.prediction_service import ImageValidationError, PredictionServiceError
from ..services.retrieval_service import RetrievalServiceError
from .predict import _read_bounded_upload

router = APIRouter(tags=["Analysis"])


@router.post(
    "/analyze",
    response_model=APIResponse[AnalyzeData],
    summary="Predict tomato leaf disease and retrieve supporting evidence",
    description=(
        "Validates the uploaded tomato leaf image, runs EfficientNet-B0 (Experiment C) "
        "classification, checks whether the server-predicted class has approved local "
        "evidence ({0, 1, 4, 5, 7, 8}; classes {2, 3, 6, 9} are temporarily unsupported), "
        "and retrieves class-scoped evidence chunks "
        "from the safety-approved ChromaDB collection. Clients cannot override the predicted "
        "class index used for retrieval. Class filtering does not fully prevent "
        "out-of-domain queries. No LLM advice or pesticide dosage is generated."
    ),
    responses={
        400: {"model": ErrorResponse, "description": "Invalid, empty, or corrupted image."},
        413: {"model": ErrorResponse, "description": "Uploaded file exceeds size limit."},
        415: {"model": ErrorResponse, "description": "Unsupported image format."},
        422: {"model": ErrorResponse, "description": "Invalid query or top_k parameter."},
        500: {"model": ErrorResponse, "description": "Unexpected prediction or retrieval error."},
        503: {"model": ErrorResponse, "description": "Model checkpoint, embeddings, or index unavailable."},
    },
)
async def analyze_leaf(
    file: UploadFile = File(..., description="Tomato leaf image file (JPEG, PNG, WEBP, BMP)."),
    query: Optional[str] = Form(
        default=None,
        max_length=1000,
        description="Optional agricultural question (English, Hindi, or Telugu).",
    ),
    top_k: Optional[int] = Form(
        default=None,
        ge=1,
        le=settings.RETRIEVAL_MAX_TOP_K,
        description="Optional maximum number of evidence chunks to retrieve (1-10).",
    ),
) -> APIResponse[AnalyzeData]:
    """Run server-side image prediction followed by class-scoped evidence retrieval."""
    try:
        file_bytes = await _read_bounded_upload(file, max_bytes=settings.max_upload_size_bytes)
        analysis = await run_in_threadpool(
            analyze_leaf_image,
            file_bytes=file_bytes,
            filename=file.filename,
            content_type=file.content_type,
            query=query,
            top_k=top_k,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except PredictionServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except RetrievalServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    finally:
        await file.close()

    return APIResponse(
        status="success",
        message=analysis.message,
        data=analysis,
    )
